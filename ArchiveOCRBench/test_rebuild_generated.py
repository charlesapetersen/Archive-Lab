"""Tests for rebuild_generated.py: the generated-output list, the pre-commit guard and --discard."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build  # noqa: E402
import rebuild_generated as rg  # noqa: E402


class GeneratedListTests(unittest.TestCase):
    def test_list_matches_build_outputs(self):
        outs = {str(getattr(build, name).relative_to(HERE.parent)) for name in dir(build) if name.startswith("OUT_")}
        self.assertEqual(outs, set(rg.GENERATED_FILES))

    def test_samples_dir_is_generated(self):
        self.assertTrue(rg.is_generated("ArchiveOCRBench/public/samples/L6.json"))
        self.assertTrue(rg.is_generated("ArchiveOCRBench/public/samples/img/L6.jpg"))

    def test_sources_are_not_generated(self):
        for path in ("ArchiveOCRBench/build.py", "ArchiveOCRBench/public/template.html",
                     "ArchiveOCRBench/site/template.html", "ArchiveOCRBench/data/world_era_provenance.json",
                     "ArchiveOCRBench/public/vendor/world-map.svg",
                     "ArchiveProcessor/segbench-results/bench-corpus/manifest-ext-v1.jsonl"):
            self.assertFalse(rg.is_generated(path), path)


class GuardVerdictTests(unittest.TestCase):
    def test_sources_only_allowed(self):
        self.assertIsNone(rg.guard_verdict(["ArchiveOCRBench/build.py", "SUITE_TODO.md"]))

    def test_generated_only_allowed_for_the_rebuild_alone(self):
        self.assertIsNone(rg.guard_verdict(list(rg.GENERATED_FILES), rebuilding=True))
        self.assertIn("rebuild_generated.py --discard", rg.guard_verdict(list(rg.GENERATED_FILES)))
        self.assertIsNotNone(rg.guard_verdict([*rg.GENERATED_FILES, "SUITE_TODO.md"], rebuilding=True))

    def test_mixed_refused_and_names_the_files(self):
        verdict = rg.guard_verdict(["ArchiveOCRBench/public/index.html", "ArchiveOCRBench/build.py"])
        self.assertIsNotNone(verdict)
        self.assertIn("ArchiveOCRBench/public/index.html", verdict)
        self.assertNotIn("ArchiveOCRBench/build.py\n", verdict.split("Unstage")[0])
        self.assertIn("--discard", verdict)


def run(cwd, *args, env=None, check=True):
    result = subprocess.run(args, cwd=cwd, text=True, capture_output=True, env=env)
    if check and result.returncode != 0:
        raise AssertionError(f"{args} failed: {result.stdout}{result.stderr}")
    return result


class ScratchRepoTests(unittest.TestCase):
    """A throwaway repository with the script and fake outputs; nothing here touches the real checkout."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "repo"
        bench = self.root / "ArchiveOCRBench"
        (bench / "public" / "samples").mkdir(parents=True)
        (bench / "data").mkdir()
        (bench / "site").mkdir()
        (bench / "rebuild_generated.py").write_text((HERE / "rebuild_generated.py").read_text())
        guard_dst = self.root / "ops" / "autonomous" / "private_val_guard.py"
        guard_dst.parent.mkdir(parents=True)
        guard_dst.write_text((HERE.parent / "ops" / "autonomous" / "private_val_guard.py").read_text())
        for path in rg.GENERATED_FILES:
            (self.root / path).write_text("old\n")
        (bench / "public" / "samples" / "L6.json").write_text("{}\n")
        (bench / "build.py").write_text("# source\n")
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env.update(GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1", GIT_AUTHOR_NAME="t",
                        GIT_AUTHOR_EMAIL="t@example.invalid", GIT_COMMITTER_NAME="t",
                        GIT_COMMITTER_EMAIL="t@example.invalid")
        self.git("init", "-q", "-b", "main")
        # An automatic repack mid-test changes .git and fails the unchanged-repo snapshot.
        self.git("config", "gc.auto", "0")
        self.git("config", "maintenance.auto", "false")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "init")
        self.script = [sys.executable, str(bench / "rebuild_generated.py")]

    def tearDown(self):
        self.tmp.cleanup()

    def git(self, *args, check=True):
        return run(self.root, "git", *args, env=self.env, check=check)

    def test_discard_restores_outputs_and_keeps_sources(self):
        (self.root / rg.GENERATED_FILES[0]).write_text("new\n")
        (self.root / "ArchiveOCRBench/public/samples/N9.json").write_text("{}\n")
        (self.root / "ArchiveOCRBench/build.py").write_text("# edited source\n")
        self.git("add", "-A")
        run(self.root, *self.script, "--discard", env=self.env)
        self.assertEqual((self.root / rg.GENERATED_FILES[0]).read_text(), "old\n")
        self.assertFalse((self.root / "ArchiveOCRBench/public/samples/N9.json").exists())
        self.assertEqual((self.root / "ArchiveOCRBench/build.py").read_text(), "# edited source\n")
        staged = self.git("diff", "--cached", "--name-only").stdout.split()
        self.assertEqual(staged, ["ArchiveOCRBench/build.py"])

    def test_installed_guard_refuses_mixed_and_hand_made_output_commits(self):
        run(self.root, *self.script, "--install", env=self.env)
        hook = self.root / ".git" / "hooks" / "pre-commit"
        self.assertIn(rg.HOOK_MARKER, hook.read_text())
        run(self.root, *self.script, "--install", env=self.env)  # idempotent
        (self.root / rg.GENERATED_FILES[1]).write_text("new\n")
        (self.root / "ArchiveOCRBench/build.py").write_text("# edited\n")
        self.git("add", "-A")
        refused = self.git("commit", "-q", "-m", "mixed", check=False)
        self.assertNotEqual(refused.returncode, 0)
        self.assertIn("mixes generated bench outputs", refused.stderr)
        self.git("reset", "-q", "HEAD", "--", rg.GENERATED_FILES[1])
        self.git("commit", "-q", "-m", "sources")
        self.git("add", "-A")
        by_hand = self.git("commit", "-q", "-m", "generated only", check=False)
        self.assertNotEqual(by_hand.returncode, 0)
        self.assertIn("committed only by rebuild_generated.py", by_hand.stderr)
        self.assertEqual(self.git("rev-list", "--count", "HEAD").stdout.strip(), "2")

    def test_guard_exempts_cherry_pick_and_catches_amend(self):
        run(self.root, *self.script, "--install", env=self.env)
        git_dir = self.root / ".git"
        (git_dir / "CHERRY_PICK_HEAD").write_text(self.git("rev-parse", "HEAD").stdout)
        (self.root / rg.GENERATED_FILES[1]).write_text("new\n")
        (self.root / "ArchiveOCRBench/build.py").write_text("# edited\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "finishing a cherry-pick of an old mixed commit")
        (git_dir / "CHERRY_PICK_HEAD").unlink(missing_ok=True)  # git clears it on commit
        (self.root / "ArchiveOCRBench/build.py").write_text("# sources only\n")
        self.git("commit", "-q", "-am", "sources")
        (self.root / rg.GENERATED_FILES[2]).write_text("new\n")
        self.git("add", "-A")
        amended = self.git("commit", "-q", "--amend", "-m", "sources plus outputs", check=False)
        self.assertNotEqual(amended.returncode, 0)
        self.assertIn("mixes generated bench outputs", amended.stderr)

    def setup_origin(self, build_text):
        (self.root / "ArchiveOCRBench/build.py").write_text(build_text)
        self.git("commit", "-q", "-am", "fake build")
        self.origin = Path(self.tmp.name) / "origin.git"
        run(self.tmp.name, "git", "clone", "-q", "--bare", str(self.root), str(self.origin), env=self.env)
        self.git("remote", "add", "origin", str(self.origin))
        self.git("fetch", "-q", "origin")
        self.parent = Path(self.tmp.name) / "wt"
        self.parent.mkdir()

    FAKE_BUILD = (
        "import sys\n"
        "if sys.argv[1:] == ['--validate']:\n"
        "    sys.exit(0)\n"
        "from pathlib import Path\n"
        "h = Path(__file__).resolve().parent\n"
        f"for p in {list(rg.GENERATED_FILES)!r}:\n"
        "    (h.parent / p).write_text('built\\n')\n"
        "(h / 'public/samples/N9.json').write_text('{}\\n')\n"
        "print('wrote outputs')\n")

    def stub(self, body):
        """A stand-in for publish-main: a scratch push to the scratch origin, never the real remote."""
        path = Path(self.tmp.name) / "stub-publish.sh"
        path.write_text("#!/bin/sh\nexport GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1\n" + body)
        path.chmod(0o755)
        return [str(path)]

    def rebuild(self, publish, dry=False):
        saved = (rg.PUBLISH, rg.WORKTREE_PARENT, rg.SAMPLE_CACHE_FILES, os.getcwd(), dict(os.environ))
        rg.PUBLISH, rg.WORKTREE_PARENT, rg.SAMPLE_CACHE_FILES = publish, self.parent, ()
        os.environ.update({k: v for k, v in self.env.items() if k.startswith("GIT_CONFIG")})
        os.chdir(self.root)
        try:
            return rg.cmd_rebuild(do_publish=not dry)
        finally:
            rg.PUBLISH, rg.WORKTREE_PARENT, rg.SAMPLE_CACHE_FILES = saved[:3]
            os.chdir(saved[3])
            os.environ.clear()
            os.environ.update(saved[4])

    def origin_log(self):
        return run(self.root, "git", "--git-dir", str(self.origin), "log", "--format=%s", "main",
                   env=self.env).stdout.split("\n")

    def test_rebuild_publishes_generated_only_and_leaves_caller_untouched(self):
        self.setup_origin(self.FAKE_BUILD)
        run(self.root, *self.script, "--install", env=self.env)  # the rebuild's own commit passes the guard
        (self.root / "ArchiveOCRBench/build.py").write_text("# caller's uncommitted edit\n")
        (self.root / "ArchiveOCRBench/untracked-result.json").write_text("{}\n")
        push = self.stub('git push -q origin HEAD:main\n')
        self.assertEqual(self.rebuild(push), 0)
        self.assertEqual(self.origin_log()[0], rg.SUBJECT)
        touched = run(self.root, "git", "--git-dir", str(self.origin), "show", "--name-only", "--format=",
                      "main", env=self.env).stdout.split()
        self.assertEqual(sorted(touched), sorted([*rg.GENERATED_FILES, "ArchiveOCRBench/public/samples/N9.json"]))
        self.assertEqual((self.root / "ArchiveOCRBench/build.py").read_text(), "# caller's uncommitted edit\n")
        self.assertTrue((self.root / "ArchiveOCRBench/untracked-result.json").exists())
        self.assertEqual(list(self.parent.iterdir()), [])  # the throwaway worktree is gone
        self.assertEqual(self.rebuild(push), 0)  # second run: outputs match, nothing to publish
        self.assertEqual(self.origin_log().count(rg.SUBJECT), 1)

    def test_rebuild_rebuilds_when_main_moves(self):
        self.setup_origin(self.FAKE_BUILD)
        flag = Path(self.tmp.name) / "moved"
        other = Path(self.tmp.name) / "other"
        run(self.tmp.name, "git", "clone", "-q", str(self.origin), str(other), env=self.env)
        push = self.stub(
            f'if [ ! -e "{flag}" ]; then touch "{flag}"\n'
            f'  cd "{other}" && echo x > SOURCE && git add SOURCE && git -c user.name=t -c user.email=t@example.invalid commit -qm "another worker" '
            f'&& git push -q origin HEAD:main\n'
            '  echo "main is not an ancestor of this commit; reconcile and verify first" >&2; exit 1\n'
            'fi\ngit push -q origin HEAD:main\n')
        self.assertEqual(self.rebuild(push), 0)
        self.assertEqual(self.origin_log()[:2], [rg.SUBJECT, "another worker"])

    def test_rebuild_stops_on_other_refusals(self):
        self.setup_origin(self.FAKE_BUILD)
        refuse = self.stub('echo "the required outgoing-history secrets scan did not pass" >&2; exit 1\n')
        with self.assertRaises(SystemExit) as caught:
            self.rebuild(refuse)
        self.assertIn("secrets scan", str(caught.exception))
        self.assertEqual(self.origin_log()[0], "fake build")
        self.assertEqual(list(self.parent.iterdir()), [])

    def test_dry_run_publishes_nothing(self):
        self.setup_origin(self.FAKE_BUILD)
        self.assertEqual(self.rebuild(self.stub("exit 99\n"), dry=True), 0)
        self.assertEqual(self.origin_log()[0], "fake build")

    def test_install_refuses_to_replace_a_foreign_hook(self):
        hook = self.root / ".git" / "hooks" / "pre-commit"
        hook.write_text("#!/bin/sh\nexit 0\n")
        result = run(self.root, *self.script, "--install", env=self.env, check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(hook.read_text(), "#!/bin/sh\nexit 0\n")

    def test_coverage_guard_refuses_new_unmapped_stratum(self):
        manifest = self.root / rg.EXT_MANIFEST
        plan = self.root / "ArchiveOCRBench/data/bench_coverage_plan.json"
        manifest.parent.mkdir(parents=True, exist_ok=True)
        plan.parent.mkdir(parents=True, exist_ok=True)
        manifest.write_text(json.dumps({"stratum": "E1"}) + "\n")  # already in HEAD and unmapped
        plan.write_text(json.dumps({"stratum_assignments": {}}))
        self.git("add", "-A")
        self.git("commit", "-q", "--no-verify", "-m", "base")
        manifest.write_text(manifest.read_text() + json.dumps({"stratum": "E2"}) + "\n")
        self.git("add", "-A")

        def verdict():
            return rg.coverage_guard_verdict([rg.EXT_MANIFEST], cwd=self.root, env=self.env)

        self.assertIn(": E2\n", verdict())
        plan.write_text(json.dumps({"stratum_assignments": {"E2": {"tier": "3"}}}))
        self.git("add", "-A")
        self.assertIsNone(verdict())

    def test_gt_guard_refuses_unpinned_script_and_wrong_digest(self):
        from hashlib import sha256

        run(self.root, *self.script, "--install", env=self.env)
        corpus = self.root / "ArchiveProcessor/scripts/segbench/corpus"
        results = self.root / "ArchiveProcessor/segbench-results/bench-corpus"
        corpus.mkdir(parents=True)
        results.mkdir(parents=True)
        real_gt = HERE.parent / "ArchiveProcessor/scripts/segbench/corpus/gt_integrity.py"
        (corpus / "gt_integrity.py").write_text(real_gt.read_text())
        readme_text = "External published ground truth.\n"
        (results / "README.md").write_text(readme_text)

        rows = [
            {"stratum": "E99", "page_id": f"p{i:02d}", "source": "s", "item_url": f"https://example.org/p{i}"}
            for i in range(20)
        ]
        (results / "manifest-ext-v1.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n")

        sys.path.insert(0, str(corpus))
        import importlib.util
        spec = importlib.util.spec_from_file_location("_test_gt", corpus / "gt_integrity.py")
        gt_mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(gt_mod)

        review = {
            "readme_sha256": sha256(readme_text.encode()).hexdigest(),
            "modules": {"gt_integrity.py": sha256((corpus / "gt_integrity.py").read_bytes()).hexdigest()},
            "strata": {
                "E99": {
                    "gt_origin": "external-human-verified",
                    "publisher": "Example",
                    "url_field": "item_url",
                    "host": "example.org",
                    "sha256": "0" * 64,  # intentionally wrong (e.g. raw-JSONL hash)
                }
            },
        }
        (corpus / "gt_review.json").write_text(json.dumps(review, indent=2) + "\n")
        self.git("add", "-A")
        refused = self.git("commit", "-q", "-m", "bad digest", check=False)
        self.assertNotEqual(refused.returncode, 0)
        self.assertIn("gt-guard", refused.stderr)
        self.assertIn("verify_draws failed", refused.stderr)

        # Fix digest, then add an unpinned script -> still refused
        review["strata"]["E99"]["sha256"] = gt_mod.draw_digest(rows)
        (corpus / "gt_review.json").write_text(json.dumps(review, indent=2) + "\n")
        (corpus / "new_builder.py").write_text("X = 1\n")
        self.git("add", "-A")
        refused2 = self.git("commit", "-q", "-m", "unpinned script", check=False)
        self.assertNotEqual(refused2.returncode, 0)
        self.assertIn("new_builder.py", refused2.stderr)

        # Pin the new script -> commit succeeds
        review["modules"]["new_builder.py"] = sha256((corpus / "new_builder.py").read_bytes()).hexdigest()
        (corpus / "gt_review.json").write_text(json.dumps(review, indent=2) + "\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "valid corpus commit")

    def test_installed_hook_validates_staged_map_inputs(self):
        registry_path = "ArchiveOCRBench/data/world_era_provenance.json"
        template_path = "ArchiveOCRBench/public/global-template.html"
        build_path = "ArchiveOCRBench/build.py"
        paths = [
            build_path, registry_path, template_path, "ArchiveOCRBench/in_domain.py",
            "ArchiveOCRBench/public_export.py", rg.BASE_MANIFEST, rg.EXT_MANIFEST, rg.GT_REVIEW,
            *(str(p.relative_to(HERE.parent)) for p in (HERE / "public" / "vendor").iterdir() if p.is_file()),
            *(rg.CORPUS_DIR + name for name in ("bench_progress.py", "common.py", "extension_manifest.py",
                                               "gt_integrity.py")),
        ]
        for path in paths:
            target = self.root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(HERE.parent / path, target)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "fixture")
        run(self.root, *self.script, "--install", env=self.env)

        original_build = (self.root / build_path).read_text()
        original_registry = (self.root / registry_path).read_text()
        original_template = (self.root / template_path).read_text()
        original_manifest = (self.root / rg.BASE_MANIFEST).read_text()
        registry = json.loads(original_registry)

        def mutate_stratum(sid, **updates):
            doc = json.loads(original_registry)
            doc["strata"][sid].update(updates)
            return json.dumps(doc)

        def delete_field(sid, field):
            doc = json.loads(original_registry)
            del doc["strata"][sid][field]
            return json.dumps(doc)

        malformed = (
            (registry_path, mutate_stratum("L84", era="pre_1500"), "unknown era ID"),
            (registry_path, mutate_stratum("L84", region="southern_europe"), "unknown region ID"),
            (registry_path, mutate_stratum("L84", medium="manuscript"), "unknown medium ID"),
            (registry_path, delete_field("L1", "medium"), "L1: missing keys medium"),
            (registry_path, mutate_stratum("L84", countries=[]), "L84: missing or invalid country codes"),
            (registry_path, json.dumps({**registry, "L0": {}}), "at the top level"),
            (registry_path, json.dumps({**registry, "strata": {
                sid: entry for sid, entry in registry["strata"].items() if sid != "L84"
            }}), "metadata missing active strata: L84"),
            (registry_path, original_registry.replace('"London, United Kingdom"', '"W52.private"'), "not public-safe"),
            (template_path, original_template.replace('return shortBase + suffix;', 'return shortBase;'),
             "malformed world map date tags"),
        )
        for path, invalid, diagnostic in malformed:
            with self.subTest(diagnostic=diagnostic):
                target = self.root / path
                original = target.read_text()
                self.assertNotEqual(invalid, original)
                target.write_text(invalid)
                self.git("add", "--", path)
                target.write_text(original)  # An unstaged correction must not hide the staged error.
                rejected = self.git("commit", "-q", "-m", "invalid staged benchmark", check=False)
                self.assertNotEqual(rejected.returncode, 0)
                self.assertIn(diagnostic, rejected.stderr)
                self.git("add", "--", path)

        # The baseline manifest is an input even when only the extension manifest or review triggers the hook.
        unknown = original_manifest.replace('"stratum":"L1"', '"stratum":"L999"')
        if unknown == original_manifest:
            unknown = original_manifest.replace('"stratum": "L1"', '"stratum": "L999"')
        self.assertNotEqual(unknown, original_manifest)
        baseline = self.root / rg.BASE_MANIFEST
        baseline.write_text(unknown)
        self.git("commit", "-q", "-am", "unrelated baseline-only commit")
        for path in (rg.EXT_MANIFEST, rg.GT_REVIEW):
            with self.subTest(trigger=path):
                target = self.root / path
                original = target.read_text()
                target.write_text(original + "\n")
                self.git("add", "--", path)
                rejected = self.git("commit", "-q", "-m", "trigger map validation", check=False)
                self.assertNotEqual(rejected.returncode, 0)
                self.assertIn("metadata missing active strata: L999", rejected.stderr)
                target.write_text(original)
                self.git("add", "--", path)

        # In a path-limited commit Git supplies a separate index. Leave an invalid template
        # staged in the main index and commit only the corrected baseline and valid build edit.
        (self.root / template_path).write_text("# invalid unstaged template for path-limited commit\n")
        self.git("add", "--", template_path)
        baseline.write_text(original_manifest)
        (self.root / build_path).write_text(original_build + "\n# harmless edit\n")
        self.git("commit", "-q", "-m", "correct inputs in partial commit", "--", rg.BASE_MANIFEST, build_path)
        self.assertEqual(self.git("diff", "--cached", "--name-only").stdout.split(), [template_path])

        (self.root / template_path).write_text(original_template)
        before = {p: p.stat().st_mtime_ns for p in self.root.rglob("*") if p.is_file()}
        run(self.root, sys.executable, build_path, "--validate", env=self.env)
        after = {p: p.stat().st_mtime_ns for p in self.root.rglob("*") if p.is_file()}
        self.assertEqual(before, after)


if __name__ == "__main__":
    unittest.main()
