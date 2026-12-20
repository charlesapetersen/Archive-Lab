#!/usr/bin/env python3
"""W46.ocr-family-coverage on Sherlock: one reader from a family never measured, on one page set, in process.

  SESSION_ROOT=<root>/<key> family_run.py MANIFEST     (MANIFEST in <root>: public895.jsonl | truth99.jsonl |
                                                         public895-<key>.jsonl, a subset family_setup.py wrote)

boxes_run.py's runner unchanged (three-page pilot gate, one record per page, resume, the settings contract the 96 run
must match), with two adapters it does not have (prepared.json `adapter`):
  vllm    vLLM's offline engine, one image and the card's prompt, greedy, at most 8,192 new tokens in a 16,384 context
          (the open sweep's limits). `mode` chat sends the open sweep's collector message, the image as the JPEG's
          own bytes (a data URL) then the prompt text, thinking off; `prompt_role` system sends the prompt as the
          system message and the image alone (CHURRO's preset). `mode` generate sends the card's raw prompt with its
          <image> placeholder (DeepSeek-OCR-2's vLLM recipe). `vllm`, `chat_kwargs` and `sampling` carry the card's engine and
          sampling settings (logits processors, processor kwargs, dots.ocr's string content format, per-request
          extra_args); `max_side` scales the
          image down to the card's longest side first (olmOCR's 1,288 px), sent as PNG so nothing is re-compressed.
  mineru  MinerU2.5 through mineru-vl-utils' two-step client (layout, then each block) on the same offline engine.
          The client reports no finish reason; a block cut at its token limit raises in the client, so that page
          is an error record and scores 0, as a cap does for the other readers.
`raw` is the reply reduced to text (family_parse; the scorers read it as a native reply), `model_raw` the reply as
written. A batch that raises is read again page by page; a page that still raises is recorded as an error, which
scores 0, and the run goes on (one bad page does not cost the model its set), unless the engine itself failed
(one_by_one): then the run stops, and a resubmitted run reads those pages again.
"""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import base64
import hashlib
import importlib
import io
import json
import os
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'new-open-boxes')]
import boxes_run as R  # noqa: E402
import family_parse as P  # noqa: E402

MAX_MODEL_LEN = 16384
LEN_KEYS = ('max_position_embeddings', 'max_sequence_length', 'seq_length', 'model_max_length')


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def model_len(snapshot):
    """The 16,384-token context of the sweep, or the model's own if smaller: vLLM refuses a max_model_len over the
    one it derives (DeepSeek-OCR-2 and MinerU2.5-Pro have 8,192). The language model's config wins over the top
    level, as in vLLM."""
    try:
        cfg = json.loads(Path(snapshot, 'config.json').read_text())
    except (OSError, ValueError):
        return MAX_MODEL_LEN
    for sub in ('text_config', 'language_config', 'llm_config'):
        if isinstance(cfg.get(sub), dict) and any(isinstance(cfg[sub].get(k), int) for k in LEN_KEYS):
            cfg = cfg[sub]
            break
    found = [cfg[k] for k in LEN_KEYS if isinstance(cfg.get(k), int) and cfg[k] > 0]
    return min([MAX_MODEL_LEN] + found)


def load_image(path, max_side=None, upscale=False, *, keep_image=True):
    """The page as PIL RGB (or None when keep_image=False) and as the URL the chat message carries: the file's own
    bytes, or a PNG of the image scaled so its longest side is max_side (down only, unless upscale: olmOCR renders
    every page to 1,288 px)."""
    from PIL import Image
    data = Path(path).read_bytes()
    with Image.open(io.BytesIO(data)) as source:
        mime = Image.MIME.get(source.format, 'image/jpeg')
        size = source.size
        needs_resize = bool(max_side and (max(size) > max_side or (upscale and max(size) < max_side)))
        if needs_resize or keep_image:
            im = source.convert('RGB')
        else:
            im = None
    if needs_resize:
        k = max_side / max(size)
        im = im.resize((max(1, round(size[0] * k)), max(1, round(size[1] * k))), Image.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, format='PNG')
        url = 'data:image/png;base64,' + base64.b64encode(buf.getvalue()).decode()
        if not keep_image:
            im = None
    else:
        url = f'data:{mime};base64,' + base64.b64encode(data).decode()
    return im, url, size


def messages(cfg, url):
    """The chat message: image then prompt (the sweep's collector), or the prompt first where the card's own client
    sends it so (`text_first`: olmOCR's build_page_query), or the prompt as the system message and the image alone
    (`prompt_role` system: CHURRO). `prompt_prefix` goes before the prompt as the card's client adds it (dots.ocr
    writes its image tokens into the text, so vLLM inserts no placeholder and newline of its own)."""
    image = {'type': 'image_url', 'image_url': {'url': url}}
    if cfg.get('prompt_role') == 'system':
        return [{'role': 'system', 'content': cfg['prompt']}, {'role': 'user', 'content': [image]}]
    text = {'type': 'text', 'text': (cfg.get('prompt_prefix') or '') + cfg['prompt']}
    if not text['text']:
        user = {'role': 'user', 'content': [image]}
    else:
        user = {'role': 'user', 'content': [text, image] if cfg.get('text_first') else [image, text]}
    if cfg.get('system_prompt'):
        return [{'role': 'system', 'content': cfg['system_prompt']}, user]
    return [user]


def _detect_gpu_vram_gb():
    """Return total VRAM in GiB of GPU 0 via nvidia-smi (avoids initializing a CUDA context in the parent process)."""
    try:
        out = subprocess.check_output(
            ['nvidia-smi', '--query-gpu=memory.total', '--format=csv,noheader,nounits'],
            text=True, stderr=subprocess.DEVNULL, timeout=10,
        ).strip()
        first = out.splitlines()[0].strip() if out else ''
        if first:
            return float(first) / 1024.0
    except Exception:  # noqa: BLE001
        pass
    return None


def _snapshot_weight_gb(cfg):
    """Estimate model weight footprint in GB from snapshot files (prefers .safetensors to avoid double-counting .bin)."""
    snap = cfg.get('snapshot')
    if snap:
        p = Path(snap)
        if p.is_dir():
            st = [f for f in p.rglob('*.safetensors') if f.is_file()]
            files = st if st else [f for f in p.rglob('*') if f.is_file() and f.suffix.lower() in ('.bin', '.pt', '.pth')]
            total = sum(f.stat().st_size for f in files)
            if total > 0:
                return total / 1e9
    limit = cfg.get('weight_limit_bytes')
    if isinstance(limit, (int, float)) and limit > 0:
        return float(limit) / 1e9
    return 0.0


def _existing_contract_engine():
    """Return recorded engine dict from sweep-contract.json or cache-contract.json in SESSION_ROOT, if present."""
    sr = os.environ.get('SESSION_ROOT')
    if not sr:
        return None
    root = Path(sr)
    for name in ('sweep-contract.json', 'cache-contract.json'):
        p = root / name
        if p.is_file():
            try:
                data = json.loads(p.read_text())
                eng = (data.get('settings') or {}).get('engine')
                if isinstance(eng, dict):
                    return eng
            except (OSError, ValueError):
                pass
    return None


def _scaled_engine_tuning(cfg, base_max_seqs, base_util, vram_gb, *, explicit_util=False, is_gdn=False):
    """Auto-scale max_num_seqs and gpu_memory_utilization upward on L4/L40S/A100/G4/H100 while keeping T4 safe."""
    if vram_gb is None or vram_gb < 20.0:
        return base_max_seqs, base_util
    wt_gb = _snapshot_weight_gb(cfg)
    util = base_util if explicit_util else max(base_util, 0.90)
    if vram_gb >= 70.0:  # A100 80 GB / G4 96 GB / H100 80 GB
        if is_gdn:
            target = 32 if (0 < wt_gb <= 10.5) else 16
        elif 0 < wt_gb <= 10.5:
            target = 64
        elif 0 < wt_gb <= 25.0:
            target = 32
        else:
            target = 16
    elif vram_gb >= 40.0:  # L40S 48 GB / A6000 48 GB
        if is_gdn:
            target = 24 if (0 < wt_gb <= 10.5) else base_max_seqs
        elif 0 < wt_gb <= 10.5:
            target = 32
        elif 0 < wt_gb <= 25.0:
            target = 16
        else:
            target = base_max_seqs
    else:  # 20–40 GiB (L4 24 GB)
        if is_gdn:
            target = 16 if (0 < wt_gb <= 10.5) else base_max_seqs
        elif 0 < wt_gb <= 5.5:
            target = 24
        elif 0 < wt_gb <= 10.5:
            target = 16
        else:
            target = base_max_seqs
    return max(base_max_seqs, target), util


def engine_kwargs(cfg, *, vram_gb=None):
    """LLM() arguments: the open sweep's limits, then the card's own (`vllm`), optionally scaled up for high-VRAM GPUs.
    A logits processor is named 'module:Class' and imported here."""
    v = dict(cfg.get('vllm') or {})
    explicit_util = 'gpu_memory_utilization' in v
    is_gdn = bool(v.get('gdn_prefill_backend'))
    kw = {'model': cfg['snapshot'], 'limit_mm_per_prompt': {'image': 1}, 'seed': 0, 'max_num_seqs': 16,
          'max_model_len': model_len(cfg['snapshot']), 'gpu_memory_utilization': 0.85}
    procs = v.pop('logits_processors', None)
    kw.update(v)
    if vram_gb is not None and not v.get('max_num_seqs_fixed'):
        kw['max_num_seqs'], kw['gpu_memory_utilization'] = _scaled_engine_tuning(
            cfg, int(kw['max_num_seqs']), float(kw['gpu_memory_utilization']), vram_gb,
            explicit_util=explicit_util, is_gdn=is_gdn,
        )
    kw.pop('max_num_seqs_fixed', None)
    if procs:
        kw['logits_processors'] = [getattr(importlib.import_module(p.split(':')[0]), p.split(':')[1]) for p in procs]
    return kw


def sampling_kwargs(cfg):
    s = dict(cfg.get('sampling') or {})
    extra = s.pop('extra_args', None)
    if extra and 'whitelist_token_ids' in extra:
        extra = {**extra, 'whitelist_token_ids': set(extra['whitelist_token_ids'])}  # the recipe passes a set
    if 'logit_bias' in s and isinstance(s['logit_bias'], dict):
        s['logit_bias'] = {int(k): float(v) for k, v in s['logit_bias'].items()}
    kw = {'temperature': 0.0, 'max_tokens': R.MAX_NEW, **s}
    if extra:
        kw['extra_args'] = extra
    return kw


def describe(kw):
    return json.loads(json.dumps(kw, default=lambda o: sorted(o) if isinstance(o, (set, frozenset))
                                 else getattr(o, '__name__', repr(o))))


def one_by_one(pages, read, size_at):
    """Each page read alone after its batch failed. A page that raises is an error record (scores 0) and the rest go
    on; but if the engine died, or every page of a batch of two or more failed, the cause is the engine, not a page:
    raise, so boxes_run writes .error.json records (a resubmitted run reads them again) and the run stops rather than
    recording the rest of the set as zeros."""
    out, errors = [], []
    for page in pages:
        try:
            out.append(read(page))
        except Exception as exc:  # noqa: BLE001
            if 'EngineDead' in type(exc).__name__ or 'EngineDead' in str(exc):
                raise
            errors.append(exc)
            out.append(('', '', [], page[size_at], {'error': f'{type(exc).__name__}: {exc}'[:500]}, 'error'))
    if len(pages) > 1 and len(errors) == len(pages):
        raise RuntimeError(f'every page of a batch of {len(pages)} failed: {type(errors[0]).__name__}: {errors[0]}')
    return out


def v1_runner():
    """vLLM 0.31 picks its v2 GPU model runner when VLLM_USE_V2_MODEL_RUNNER is unset, and that runner refuses a v1
    logits processor class at engine load (DeepSeek-OCR-2's NGramPerReqLogitsProcessor, job 52765255; mineru-vl-utils'
    VllmV1NoRepeatNGramLogitsProcessor, job 52765258). Set to 0 it is False, the v1 runner the processors were written
    for (vllm/envs.py at v0.31.0). Only routes with such a processor set it; the others keep vLLM's own choice."""
    os.environ['VLLM_USE_V2_MODEL_RUNNER'] = '0'


class Vllm:
    kind = 'vllm'

    def __init__(self, cfg, llm=None):
        # Spawned, not forked: a forked engine deadlocked in boxes_run's granite route (job 50536486).
        os.environ.setdefault('VLLM_WORKER_MULTIPROC_METHOD', 'spawn')
        self.cfg, self.reduce = cfg, P.REDUCE[cfg['reduce']]
        vram_gb = None if llm is not None else _detect_gpu_vram_gb()
        self.engine = engine_kwargs(cfg, vram_gb=vram_gb)
        bound_engine = None if llm is not None else _existing_contract_engine()
        if bound_engine is not None:
            # Only adopt bound max_num_seqs / util when they fit within this GPU's safe ceiling
            # (prevents forcing A100's 64 seqs onto a 16 GB T4; mismatch then fails closed in boxes_run).
            b_seqs = bound_engine.get('max_num_seqs')
            b_util = bound_engine.get('gpu_memory_utilization')
            if (isinstance(b_seqs, int) and b_seqs <= int(self.engine['max_num_seqs'])
                    and isinstance(b_util, (int, float)) and float(b_util) <= float(self.engine['gpu_memory_utilization'])):
                self.engine['max_num_seqs'] = b_seqs
                self.engine['gpu_memory_utilization'] = float(b_util)
        # Cap chunk_size at 64 so host RAM and disconnect blast radius stay bounded.
        self.chunk_size = min(64, max(32, int(self.engine.get('max_num_seqs', 16)) * 2))
        self.sampling = sampling_kwargs(cfg)
        if self.engine.get('logits_processors'):
            v1_runner()
        if self.cfg.get('reduce') == 'deepseek':
            # Job 53897378: vLLM 0.31 deepencoder.py's _deepencoder_rel_pos_attention_kernel reads module global LOG2E
            # without tl.constexpr, which Triton rejects unless TRITON_ALLOW_NON_CONSTEXPR_GLOBALS=1.
            os.environ['TRITON_ALLOW_NON_CONSTEXPR_GLOBALS'] = '1'
        if llm is None:
            from vllm import LLM, SamplingParams
            llm = LLM(**self.engine)
            self.params = SamplingParams(**self.sampling)
        else:  # tests
            self.params = self.sampling
        self.llm = llm

    def settings(self):
        settings = {'engine': describe(self.engine), 'sampling': describe(self.sampling), 'mode': self.cfg['mode'],
                'prompt_role': self.cfg.get('prompt_role', 'user'), 'text_first': bool(self.cfg.get('text_first')),
                'prompt_prefix': self.cfg.get('prompt_prefix'), 'max_side': self.cfg.get('max_side'),
                'upscale': bool(self.cfg.get('upscale')),
                'chat_template_kwargs': {'enable_thinking': False} if self.cfg['mode'] == 'chat' else None,
                'chat_kwargs': self.cfg.get('chat_kwargs'),
                'reduce': self.cfg['reduce'], 'family_run_sha256': sha(__file__), 'family_parse_sha256': sha(P.__file__),
                'vllm_worker_multiproc_method': os.environ['VLLM_WORKER_MULTIPROC_METHOD'],
                'vllm_use_v2_model_runner': os.environ.get('VLLM_USE_V2_MODEL_RUNNER'),
                'triton_allow_non_constexpr_globals': os.environ.get('TRITON_ALLOW_NON_CONSTEXPR_GLOBALS')}
        if self.cfg.get('system_prompt'):
            settings['system_prompt_sha256'] = hashlib.sha256(self.cfg['system_prompt'].encode()).hexdigest()
        return settings

    def _generate(self, pages):
        if self.cfg['mode'] == 'chat':
            convs = [messages(self.cfg, url) for _, url, _ in pages]
            return self.llm.chat(convs, self.params, use_tqdm=False, chat_template_kwargs={'enable_thinking': False},
                                 **(self.cfg.get('chat_kwargs') or {}))
        reqs = [{'prompt': self.cfg['prompt'], 'multi_modal_data': {'image': im}} for im, _, _ in pages]
        return self.llm.generate(reqs, self.params, use_tqdm=False)

    def _record(self, out, size):
        c = out.outputs[0]
        text, boxes = self.reduce(c.text)
        usage = {'prompt_tokens': len(out.prompt_token_ids or []), 'completion_tokens': len(c.token_ids)}
        finish = c.finish_reason if c.finish_reason in ('stop', 'length') else str(c.finish_reason)
        return c.text, text, boxes, size, usage, finish

    def read_many(self, paths):
        max_side, upscale = self.cfg.get('max_side'), self.cfg.get('upscale')
        # In chat mode _generate() only sends the data URL, so drop the decoded PIL bitmap to keep host RAM low.
        keep_image = self.cfg.get('mode') != 'chat'
        if len(paths) > 1:
            with ThreadPoolExecutor(max_workers=min(8, len(paths))) as pool:
                pages = list(pool.map(lambda p: load_image(p, max_side, upscale, keep_image=keep_image), paths))
        else:
            pages = [load_image(p, max_side, upscale, keep_image=keep_image) for p in paths]
        try:  # every record built before any is yielded, so a failure part-way never repeats a page
            done = [self._record(out, size) for out, (_, _, size) in zip(self._generate(pages), pages, strict=True)]
        except Exception:  # noqa: BLE001  read again one at a time, so only the page that fails is lost
            done = None
        if done is not None:
            yield from done
            return
        yield from one_by_one(pages, lambda page: self._record(self._generate([page])[0], page[2]), 2)


class MinerU:
    kind = 'mineru'

    def __init__(self, cfg, client=None):
        os.environ.setdefault('VLLM_WORKER_MULTIPROC_METHOD', 'spawn')
        self.cfg = cfg
        self.engine = {**engine_kwargs({**cfg, 'vllm': {}}), **(cfg.get('vllm') or {})}
        self.engine.pop('logits_processors', None)  # MinerU's own processor, below
        self.engine.pop('limit_mm_per_prompt', None)
        v1_runner()  # MinerULogitsProcessor is a v1 processor
        if client is None:
            from mineru_vl_utils import MinerUClient, MinerULogitsProcessor
            from vllm import LLM
            client = MinerUClient(backend='vllm-engine',
                                  vllm_llm=LLM(**self.engine, logits_processors=[MinerULogitsProcessor]))
        self.client = client

    def settings(self):
        seen = {}
        for k, v in sorted(vars(self.client).items()):
            if isinstance(v, (int, float, bool, str)) or k.endswith(('prompts', 'sampling_params', 'image_size')):
                seen[k] = repr(v)[:2000]
        return {'engine': describe(self.engine), 'client': 'mineru-vl-utils MinerUClient, backend vllm-engine, '
                'two_step_extract; finish reasons not reported (a truncated block raises: an error record)',
                'client_settings': seen, 'mineru_vl_utils': R.version('mineru-vl-utils'),
                'family_run_sha256': sha(__file__), 'family_parse_sha256': sha(P.__file__),
                'vllm_worker_multiproc_method': os.environ['VLLM_WORKER_MULTIPROC_METHOD'],
                'vllm_use_v2_model_runner': os.environ.get('VLLM_USE_V2_MODEL_RUNNER'),
                'triton_allow_non_constexpr_globals': os.environ.get('TRITON_ALLOW_NON_CONSTEXPR_GLOBALS')}

    def _one(self, blocks, size):
        dicts = [b if isinstance(b, dict) else {k: getattr(b, k, None) for k in ('type', 'bbox', 'angle', 'content')}
                 for b in blocks]
        text, boxes = P.mineru(dicts)
        return json.dumps(dicts, ensure_ascii=False, default=repr), text, boxes, size, {'blocks': len(dicts)}, 'stop'

    def read_many(self, paths):
        pages = [load_image(p)[::2] for p in paths]   # (PIL image, original size)
        batch = getattr(self.client, 'batch_two_step_extract', None)
        if batch:
            try:
                done = [self._one(blocks, size) for blocks, (_, size) in zip(batch([im for im, _ in pages]), pages,
                                                                            strict=True)]
            except Exception:  # noqa: BLE001
                done = None
            if done is not None:
                yield from done
                return
        yield from one_by_one(pages, lambda page: self._one(self.client.two_step_extract(page[0]), page[1]), 1)


R.ADAPTERS.update(vllm=Vllm, mineru=MinerU)

if __name__ == '__main__':
    # As boxes_run: exit outright, so a spawned engine never holds the card after the run (job 50573600).
    try:
        R.main()
    except BaseException:
        import traceback
        traceback.print_exc()
        sys.stdout.flush(); sys.stderr.flush()
        os._exit(1)
    sys.stdout.flush(); sys.stderr.flush()
    os._exit(0)
