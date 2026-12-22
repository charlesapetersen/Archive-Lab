#!/usr/bin/env python3
"""Convert the pinned Apache-2.0 Indra Tiny OCR graphs (det, rec, order) to Core ML.

Use onnx==1.23.2, onnxruntime==1.32.0 and coremltools==9.0 on macOS.
Run with the pinned datalab-to/indra-tiny folder and the Resources output directory.
Each converted .mlpackage is verified against ONNX Runtime CPU before saving.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import coremltools as ct
from coremltools.converters.mil import Builder as mb
from coremltools.converters.mil.mil import types
from coremltools.converters.mil.mil.var import Var
import numpy as np
import onnx
from onnx import helper, numpy_helper
import onnxruntime as ort

SOURCE = "https://huggingface.co/datalab-to/indra-tiny/tree/3ad0f39b22b21028792139f257a80986b51ea51b"
EXPECTED_SHA256 = {
    "det.onnx": "3b7af3238a3fdc7e",
    "rec.onnx": "b8606c991c411b4f",
    "order.onnx": "bed19d0e6d1fdc4b",
    "meta.json": "269982c8d8773244",
}

ONNX_TO_MIL_DTYPE = {
    1: "fp32",
    2: "uint8",
    3: "int8",
    6: "int32",
    7: "int32",  # Core ML MIL uses int32 for integer indices/shapes
    9: "bool",
    10: "fp16",
    11: "fp32",
}


def is_var(x):
    return isinstance(x, Var)


def to_var(x):
    if is_var(x):
        return x
    arr = np.asarray(x)
    if arr.dtype == np.int64:
        arr = arr.astype(np.int32)
    return mb.const(val=arr)


def as_np(x):
    if is_var(x):
        return np.asarray(x.val) if x.val is not None else None
    return np.asarray(x)


def dequantize(weight, scale, axis=0, block_size=0):
    if block_size:
        scale = np.repeat(scale, block_size, axis=axis)
        out = weight.astype(np.float32) * np.take(scale.astype(np.float32), np.arange(weight.shape[axis]), axis=axis)
        return out.astype(scale.dtype)
    shape = [1] * weight.ndim
    shape[axis] = weight.shape[axis]
    # Preserve ONNX DequantizeLinear output dtype (FP16 when scale is FP16) for exact ORT parity.
    return (weight.astype(np.float32) * scale.astype(np.float32).reshape(shape)).astype(scale.dtype)


def translate_graph(graph, inputs_dict, output_names):
    values = {t.name: numpy_helper.to_array(t) for t in graph.initializer}
    values.update(inputs_dict)

    def get(name):
        return None if name == "" else values[name]

    nodes = list(graph.node)
    idx_node = 0
    while idx_node < len(nodes):
        node = nodes[idx_node]
        # Fuse ONNX 6D SpaceToDepth (CRD, block=2, N=1) in det.onnx so tensor rank stays <= 5 for Core ML.
        if (
            node.op_type == "Unsqueeze"
            and idx_node + 9 < len(nodes)
            and nodes[idx_node + 2].op_type == "Reshape"
            and nodes[idx_node + 4].op_type == "Reshape"
            and nodes[idx_node + 5].op_type == "Transpose"
            and nodes[idx_node + 7].op_type == "Reshape"
            and nodes[idx_node + 9].op_type == "Squeeze"
        ):
            vx = to_var(get(node.input[0]))  # [1, C, H, W]
            sh = mb.shape(x=vx)
            c = mb.gather(x=sh, indices=np.int32(1), axis=0)
            h = mb.gather(x=sh, indices=np.int32(2), axis=0)
            w = mb.gather(x=sh, indices=np.int32(3), axis=0)
            h2 = mb.floor_div(x=h, y=np.int32(2))
            w2 = mb.floor_div(x=w, y=np.int32(2))
            c4 = mb.mul(x=c, y=np.int32(4))
            sh5 = mb.concat(values=[
                mb.expand_dims(x=c, axes=[0]),
                mb.expand_dims(x=h2, axes=[0]),
                mb.const(val=np.array([2], dtype=np.int32)),
                mb.expand_dims(x=w2, axes=[0]),
                mb.const(val=np.array([2], dtype=np.int32)),
            ], axis=0)
            r5 = mb.reshape(x=vx, shape=sh5)
            t5 = mb.transpose(x=r5, perm=[0, 2, 4, 1, 3])
            sh4 = mb.concat(values=[
                mb.const(val=np.array([1], dtype=np.int32)),
                mb.expand_dims(x=c4, axes=[0]),
                mb.expand_dims(x=h2, axes=[0]),
                mb.expand_dims(x=w2, axes=[0]),
            ], axis=0)
            values[nodes[idx_node + 9].output[0]] = mb.reshape(x=t5, shape=sh4)
            idx_node += 10
            continue
        idx_node += 1

        args = [get(name) for name in node.input]
        attrs = {a.name: helper.get_attribute_value(a) for a in node.attribute}
        op = node.op_type

        if op == "Constant":
            res = numpy_helper.to_array(attrs["value"])
        elif op == "DequantizeLinear":
            res = dequantize(as_np(args[0]), as_np(args[1]), axis=attrs.get("axis", 0), block_size=attrs.get("block_size", 0))
        elif op == "Cast":
            to = attrs["to"]
            if not is_var(args[0]):
                np_dt = helper.tensor_dtype_to_np_dtype(to)
                if np_dt == np.int64:
                    np_dt = np.int32
                res = np.asarray(args[0]).astype(np_dt)
            else:
                res = mb.cast(x=args[0], dtype=ONNX_TO_MIL_DTYPE[to])
        elif op == "Conv":
            x = to_var(args[0])
            w = as_np(args[1]).astype(np.float32)
            b = as_np(args[2]).astype(np.float32) if len(args) > 2 and args[2] is not None else None
            ndim = w.ndim - 2
            pads = attrs.get("pads", [0] * (2 * ndim))
            pad = np.array(pads).reshape(2, ndim).T.flatten()
            kwargs = dict(
                x=x,
                weight=w,
                pad_type="custom",
                pad=pad,
                strides=attrs.get("strides", [1] * ndim),
                dilations=attrs.get("dilations", [1] * ndim),
                groups=attrs.get("group", 1),
            )
            if b is not None:
                kwargs["bias"] = b
            res = mb.conv(**kwargs)
        elif op == "BatchNormalization":
            res = mb.batch_norm(
                x=to_var(args[0]),
                mean=as_np(args[3]).astype(np.float32),
                variance=as_np(args[4]).astype(np.float32),
                gamma=as_np(args[1]).astype(np.float32),
                beta=as_np(args[2]).astype(np.float32),
                epsilon=float(attrs.get("epsilon", 1e-5)),
            )
        elif op == "LayerNormalization":
            x = to_var(args[0])
            axis = attrs.get("axis", -1)
            if axis < 0:
                axis = len(x.shape) + axis
            kwargs = dict(
                x=x,
                axes=list(range(axis, len(x.shape))),
                gamma=as_np(args[1]).astype(np.float32),
                epsilon=float(attrs.get("epsilon", 1e-5)),
            )
            if len(args) > 2 and args[2] is not None:
                kwargs["beta"] = as_np(args[2]).astype(np.float32)
            res = mb.layer_norm(**kwargs)
        elif op == "HardSwish":
            x = to_var(args[0])
            res = mb.mul(x=x, y=mb.sigmoid_hard(x=x, alpha=1.0 / 6.0, beta=0.5))
        elif op == "Sigmoid":
            res = mb.sigmoid(x=to_var(args[0]))
        elif op == "Relu":
            res = mb.relu(x=to_var(args[0]))
        elif op == "Softplus":
            res = mb.softplus(x=to_var(args[0]))
        elif op == "Erf":
            res = mb.erf(x=to_var(args[0]))
        elif op == "Sin":
            res = mb.sin(x=to_var(args[0]))
        elif op == "Cos":
            res = mb.cos(x=to_var(args[0]))
        elif op == "Abs":
            res = mb.abs(x=to_var(args[0]))
        elif op == "Sqrt":
            res = mb.sqrt(x=to_var(args[0]))
        elif op == "Not":
            res = np.logical_not(args[0]) if not is_var(args[0]) else mb.logical_not(x=args[0])
        elif op in ("Add", "Sub", "Mul", "Div", "Pow", "Mod", "Less", "Equal", "And", "Xor"):
            a, b = args[0], args[1]
            if not is_var(a) and not is_var(b):
                a, b = np.asarray(a), np.asarray(b)
                if op == "Add": res = a + b
                elif op == "Sub": res = a - b
                elif op == "Mul": res = a * b
                elif op == "Div": res = a // b if np.issubdtype(a.dtype, np.integer) and np.issubdtype(b.dtype, np.integer) else a / b
                elif op == "Pow": res = np.power(a, b)
                elif op == "Mod": res = np.mod(a, b)
                elif op == "Less": res = a < b
                elif op == "Equal": res = a == b
                elif op == "And": res = np.logical_and(a, b)
                elif op == "Xor": res = np.logical_xor(a, b)
            else:
                va, vb = to_var(a), to_var(b)
                if types.is_float(va.dtype) and types.is_int(vb.dtype):
                    vb = mb.cast(x=vb, dtype="fp32")
                elif types.is_int(va.dtype) and types.is_float(vb.dtype):
                    va = mb.cast(x=va, dtype="fp32")
                if op == "Add": res = mb.add(x=va, y=vb)
                elif op == "Sub": res = mb.sub(x=va, y=vb)
                elif op == "Mul": res = mb.mul(x=va, y=vb)
                elif op == "Div":
                    res = mb.floor_div(x=va, y=vb) if (types.is_int(va.dtype) and types.is_int(vb.dtype)) else mb.real_div(x=va, y=vb)
                elif op == "Pow": res = mb.pow(x=va, y=vb)
                elif op == "Mod": res = mb.mod(x=va, y=vb)
                elif op == "Less": res = mb.less(x=va, y=vb)
                elif op == "Equal": res = mb.equal(x=va, y=vb)
                elif op == "And": res = mb.logical_and(x=va, y=vb)
                elif op == "Xor": res = mb.logical_xor(x=va, y=vb)
        elif op == "Where":
            res = mb.select(cond=to_var(args[0]), a=to_var(args[1]), b=to_var(args[2]))
        elif op == "Clip":
            x = to_var(args[0])
            mn = as_np(args[1]) if len(args) > 1 and args[1] is not None else None
            mx = as_np(args[2]) if len(args) > 2 and args[2] is not None else None
            if mn is not None and mx is not None:
                res = mb.clip(x=x, alpha=float(mn), beta=float(mx))
            elif mn is not None:
                res = mb.maximum(x=x, y=to_var(mn.astype(np.float32) if types.is_float(x.dtype) else mn.astype(np.int32)))
            elif mx is not None:
                y = to_var(args[2])
                if types.is_int(x.dtype) and not types.is_int(y.dtype):
                    y = mb.cast(x=y, dtype="int32")
                res = mb.minimum(x=x, y=y)
            else:
                res = x
        elif op == "MatMul":
            res = mb.matmul(x=to_var(args[0]), y=to_var(args[1]))
        elif op == "Gemm":
            w = as_np(args[1]).astype(np.float32)
            b = as_np(args[2]).astype(np.float32) if len(args) > 2 and args[2] is not None else None
            if not attrs.get("transB", 0):
                w = w.T
            kwargs = dict(x=to_var(args[0]), weight=w)
            if b is not None:
                kwargs["bias"] = b
            res = mb.linear(**kwargs)
        elif op == "Softmax":
            res = mb.softmax(x=to_var(args[0]), axis=int(attrs.get("axis", -1)))
        elif op == "ArgMax":
            res = mb.reduce_argmax(x=to_var(args[0]), axis=int(attrs.get("axis", 0)), keep_dims=bool(attrs.get("keepdims", 1)))
        elif op == "ReduceMean":
            axes = as_np(args[1]).astype(np.int32).tolist() if len(args) > 1 and args[1] is not None else attrs.get("axes")
            res = mb.reduce_mean(x=to_var(args[0]), axes=axes, keep_dims=bool(attrs.get("keepdims", 1)))
        elif op == "ReduceSum":
            axes = as_np(args[1]).astype(np.int32).tolist() if len(args) > 1 and args[1] is not None else attrs.get("axes")
            res = mb.reduce_sum(x=to_var(args[0]), axes=axes, keep_dims=bool(attrs.get("keepdims", 1)))
        elif op == "Shape":
            res = np.array(np.asarray(args[0]).shape, dtype=np.int32) if not is_var(args[0]) else mb.shape(x=args[0])
        elif op == "Gather":
            axis = int(attrs.get("axis", 0))
            if not is_var(args[0]) and not is_var(args[1]):
                res = np.take(np.asarray(args[0]), np.asarray(args[1]), axis=axis)
            else:
                res = mb.gather(x=to_var(args[0]), indices=to_var(args[1]), axis=axis)
        elif op == "Unsqueeze":
            axes = as_np(args[1]).astype(np.int32).tolist() if len(args) > 1 else list(attrs["axes"])
            res = np.expand_dims(np.asarray(args[0]), axis=tuple(axes)) if not is_var(args[0]) else mb.expand_dims(x=args[0], axes=axes)
        elif op == "Squeeze":
            axes = as_np(args[1]).astype(np.int32).tolist() if len(args) > 1 and args[1] is not None else attrs.get("axes")
            if not is_var(args[0]):
                res = np.squeeze(np.asarray(args[0]), axis=tuple(axes) if axes is not None else None)
            else:
                kwargs = dict(x=args[0])
                if axes is not None:
                    kwargs["axes"] = axes
                res = mb.squeeze(**kwargs)
        elif op == "Concat":
            axis = int(attrs["axis"])
            if all(not is_var(a) for a in args):
                res = np.concatenate([np.asarray(a) for a in args], axis=axis)
            else:
                vs = [to_var(a) for a in args]
                if any(types.is_float(v.dtype) for v in vs):
                    vs = [mb.cast(x=v, dtype="fp32") if not types.is_float(v.dtype) else v for v in vs]
                res = mb.concat(values=vs, axis=axis, interleave=False)
        elif op == "Reshape":
            x, shape = args[0], args[1]
            allowzero = int(attrs.get("allowzero", 0))
            if not is_var(x) and not is_var(shape):
                arr = np.asarray(x)
                sh = np.asarray(shape).astype(np.int64).tolist()
                if allowzero == 0:
                    sh = [arr.shape[i] if d == 0 else d for i, d in enumerate(sh)]
                res = np.reshape(arr, sh)
            else:
                vx = to_var(x)
                sv = as_np(shape)
                if sv is not None:
                    sh_list = sv.astype(np.int32).tolist()
                    if allowzero == 0 and any(d == 0 for d in sh_list):
                        xsh = mb.shape(x=vx)
                        parts = [
                            mb.expand_dims(x=mb.gather(x=xsh, indices=np.int32(i), axis=0), axes=[0])
                            if d == 0 else mb.const(val=np.array([d], dtype=np.int32))
                            for i, d in enumerate(sh_list)
                        ]
                        res = mb.reshape(x=vx, shape=mb.concat(values=parts, axis=0))
                    else:
                        res = mb.reshape(x=vx, shape=sh_list)
                else:
                    res = mb.reshape(x=vx, shape=to_var(shape))
        elif op == "Transpose":
            perm = list(attrs["perm"])
            res = np.transpose(np.asarray(args[0]), perm) if not is_var(args[0]) else mb.transpose(x=args[0], perm=perm)
        elif op == "Flatten":
            if int(attrs.get("axis", 1)) != 1:
                raise ValueError(f"Unsupported Flatten axis={attrs.get('axis')}")
            res = mb.flatten2d(x=to_var(args[0]))
        elif op == "Slice":
            x = args[0]
            starts, ends = as_np(args[1]), as_np(args[2])
            axes = as_np(args[3]) if len(args) > 3 and args[3] is not None else None
            steps = as_np(args[4]) if len(args) > 4 and args[4] is not None else None
            if not is_var(x) and starts is not None and ends is not None:
                arr = np.asarray(x)
                ndim = arr.ndim
                axes = np.arange(len(starts)) if axes is None else axes
                steps = np.ones(len(starts), dtype=np.int64) if steps is None else steps
                sl = [slice(None)] * ndim
                for a, s, e, st in zip(axes, starts, ends, steps):
                    sl[int(a) % ndim] = slice(int(s), int(e), int(st))
                res = arr[tuple(sl)]
            else:
                vx = to_var(x)
                ndim = len(vx.shape)
                axes_l = [int(a) % ndim for a in (axes if axes is not None else range(len(starts)))]
                steps_l = [int(st) for st in (steps if steps is not None else [1] * len(axes_l))]
                st_list = [1] * ndim
                b_mask, e_mask = [True] * ndim, [True] * ndim
                if starts is not None and ends is not None:
                    b_arr, e_arr = [0] * ndim, [0] * ndim
                    for i, a in enumerate(axes_l):
                        st_list[a] = steps_l[i]
                        b_arr[a] = int(starts[i])
                        b_mask[a] = False
                        e_val = int(ends[i])
                        if e_val >= 2**31 - 1:
                            e_mask[a] = True
                        else:
                            e_arr[a] = e_val
                            e_mask[a] = False
                    res = mb.slice_by_index(
                        x=vx,
                        begin=np.array(b_arr, dtype=np.int32),
                        end=np.array(e_arr, dtype=np.int32),
                        stride=np.array(st_list, dtype=np.int32),
                        begin_mask=b_mask,
                        end_mask=e_mask,
                    )
                else:
                    b_list = [mb.const(val=np.int32(0)) for _ in range(ndim)]
                    e_list = [mb.const(val=np.int32(0)) for _ in range(ndim)]
                    for i, a in enumerate(axes_l):
                        st_list[a] = steps_l[i]
                        b_list[a] = mb.const(val=np.int32(int(starts[i]))) if starts is not None else mb.gather(x=to_var(args[1]), indices=np.int32(i), axis=0)
                        b_mask[a] = False
                        if ends is not None:
                            e_val = int(ends[i])
                            if e_val >= 2**31 - 1:
                                e_mask[a] = True
                            else:
                                e_list[a] = mb.const(val=np.int32(e_val))
                                e_mask[a] = False
                        else:
                            e_list[a] = mb.gather(x=to_var(args[2]), indices=np.int32(i), axis=0)
                            e_mask[a] = False
                    res = mb.slice_by_index(
                        x=vx,
                        begin=mb.concat(values=[mb.expand_dims(x=v, axes=[0]) for v in b_list], axis=0),
                        end=mb.concat(values=[mb.expand_dims(x=v, axes=[0]) for v in e_list], axis=0),
                        stride=np.array(st_list, dtype=np.int32),
                        begin_mask=b_mask,
                        end_mask=e_mask,
                    )
        elif op == "Resize":
            x = to_var(args[0])
            sv = as_np(args[3])
            if sv is not None:
                res = mb.resize_nearest_neighbor(x=x, target_size_height=int(sv[2]), target_size_width=int(sv[3]))
            else:
                res = mb.upsample_nearest_neighbor(x=x, scale_factor_height=2, scale_factor_width=2)
        elif op == "DepthToSpace":
            vx = to_var(args[0])
            bs = int(attrs["blocksize"])
            if attrs.get("mode", b"DCR") == b"CRD":
                sh = mb.shape(x=vx)
                c = mb.gather(x=sh, indices=np.int32(1), axis=0)
                h = mb.gather(x=sh, indices=np.int32(2), axis=0)
                w = mb.gather(x=sh, indices=np.int32(3), axis=0)
                cout = mb.floor_div(x=c, y=np.int32(bs * bs))
                sh5 = mb.concat(values=[
                    mb.expand_dims(x=cout, axes=[0]),
                    mb.const(val=np.array([bs, bs], dtype=np.int32)),
                    mb.expand_dims(x=h, axes=[0]),
                    mb.expand_dims(x=w, axes=[0]),
                ], axis=0)
                t5 = mb.transpose(x=mb.reshape(x=vx, shape=sh5), perm=[0, 3, 1, 4, 2])
                sh4 = mb.concat(values=[
                    mb.const(val=np.array([1], dtype=np.int32)),
                    mb.expand_dims(x=cout, axes=[0]),
                    mb.expand_dims(x=mb.mul(x=h, y=np.int32(bs)), axes=[0]),
                    mb.expand_dims(x=mb.mul(x=w, y=np.int32(bs)), axes=[0]),
                ], axis=0)
                res = mb.reshape(x=t5, shape=sh4)
            else:
                res = mb.pixel_shuffle(x=vx, upscale_factor=bs)
        elif op == "Split":
            x = to_var(args[0])
            axis = int(attrs.get("axis", 0))
            if len(args) > 1 and args[1] is not None:
                outs = mb.split(x=x, split_sizes=as_np(args[1]).astype(np.int32).tolist(), axis=axis)
            else:
                outs = mb.split(x=x, num_splits=len(node.output), axis=axis)
            for out_name, out_val in zip(node.output, outs):
                values[out_name] = out_val
            continue
        elif op == "ConstantOfShape":
            val_arr = numpy_helper.to_array(attrs["value"])
            scalar = float(val_arr.flat[0]) if np.issubdtype(val_arr.dtype, np.floating) else int(val_arr.flat[0])
            res = mb.fill(shape=to_var(args[0]), value=np.float32(scalar) if isinstance(scalar, float) else np.int32(scalar))
        elif op == "Range":
            res = mb.range_1d(start=to_var(args[0]), end=to_var(args[1]), step=to_var(args[2]))
        elif op == "MaxPool":
            k = list(attrs["kernel_shape"])
            p = list(attrs.get("pads", [0] * (2 * len(k))))
            res = mb.max_pool(x=to_var(args[0]), kernel_sizes=k, strides=list(attrs.get("strides", [1] * len(k))),
                              pad_type="custom", pad=np.array(p).reshape(2, len(k)).T.flatten())
        elif op == "AveragePool":
            k = list(attrs["kernel_shape"])
            p = list(attrs.get("pads", [0] * (2 * len(k))))
            res = mb.avg_pool(x=to_var(args[0]), kernel_sizes=k, strides=list(attrs.get("strides", [1] * len(k))),
                              pad_type="custom", pad=np.array(p).reshape(2, len(k)).T.flatten(),
                              exclude_padding_from_average=not bool(attrs.get("count_include_pad", 0)))
        else:
            raise ValueError(f"Unsupported op: {op}")

        values[node.output[0]] = res

    return tuple(mb.identity(x=to_var(values[name]), name=name) for name in output_names)


def verify_sha256(path: Path, expected_prefix: str) -> str:
    digest = sha256(path.read_bytes()).hexdigest()
    if not digest.startswith(expected_prefix):
        raise ValueError(f"{path.name} digest {digest} does not start with {expected_prefix}")
    return digest


def stamp_metadata(model, description: str, onnx_sha256: str):
    model.author = "Datalab"
    model.license = "Apache-2.0"
    model.short_description = description
    model.user_defined_metadata["source"] = SOURCE
    model.user_defined_metadata["onnx_sha256"] = onnx_sha256


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("indra_tiny_dir", type=Path)
    parser.add_argument("resources_dir", type=Path)
    args = parser.parse_args()
    args.resources_dir.mkdir(parents=True, exist_ok=True)

    digests = {name: verify_sha256(args.indra_tiny_dir / name, prefix) for name, prefix in EXPECTED_SHA256.items()}
    rng = np.random.default_rng(52)

    # 1. Line detector (det.onnx)
    det_onnx = onnx.load(str(args.indra_tiny_dir / "det.onnx"))
    H_dim = ct.RangeDim(lower_bound=32, upper_bound=2048, default=1024)
    W_dim = ct.RangeDim(lower_bound=32, upper_bound=2048, default=768)

    @mb.program(input_specs=[mb.TensorSpec(shape=(1, 1, H_dim.symbol, W_dim.symbol))], opset_version=ct.target.macOS14)
    def det_prog(x):
        return translate_graph(det_onnx.graph, {"x": x}, ["out"])

    det_ml = ct.convert(
        det_prog, convert_to="mlprogram", minimum_deployment_target=ct.target.macOS14,
        compute_precision=ct.precision.FLOAT32, compute_units=ct.ComputeUnit.CPU_ONLY,
        inputs=[ct.TensorType(name="x", shape=(1, 1, H_dim, W_dim), dtype=np.float32)],
    )
    stamp_metadata(det_ml, "Indra Tiny line detector, converted from ONNX to Core ML.", digests["det.onnx"])
    sess_det = ort.InferenceSession(str(args.indra_tiny_dir / "det.onnx"), providers=["CPUExecutionProvider"])
    det_max = 0.0
    for h, w in [(512, 384), (1024, 768), (768, 1024)]:
        inp = rng.random((1, 1, h, w), dtype=np.float32)
        exp, = sess_det.run(None, {"x": inp})
        act = det_ml.predict({"x": inp})["out"]
        np.testing.assert_allclose(act, exp, atol=1e-4, rtol=0)
        det_max = max(det_max, float(np.max(np.abs(act - exp))))
    det_ml.save(str(args.resources_dir / "IndraTinyDet.mlpackage"))
    print(f"IndraTinyDet.mlpackage: max_abs_diff={det_max:.6g}")

    # 2. Line recognizer (rec.onnx)
    rec_onnx = onnx.load(str(args.indra_tiny_dir / "rec.onnx"))
    B_dim = ct.RangeDim(lower_bound=1, upper_bound=64, default=1)
    RW_dim = ct.RangeDim(lower_bound=32, upper_bound=4096, default=256)

    @mb.program(
        input_specs=[
            mb.TensorSpec(shape=(B_dim.symbol, 1, 96, RW_dim.symbol)),
            mb.TensorSpec(shape=(B_dim.symbol,), dtype=types.int32),
        ],
        opset_version=ct.target.macOS14,
    )
    def rec_prog(x, widths):
        return translate_graph(rec_onnx.graph, {"x": x, "widths": widths}, ["ids", "lengths", "logits"])

    rec_ml = ct.convert(
        rec_prog, convert_to="mlprogram", minimum_deployment_target=ct.target.macOS14,
        compute_precision=ct.precision.FLOAT32, compute_units=ct.ComputeUnit.CPU_ONLY,
        inputs=[
            ct.TensorType(name="x", shape=(B_dim, 1, 96, RW_dim), dtype=np.float32),
            ct.TensorType(name="widths", shape=(B_dim,), dtype=np.int32),
        ],
    )
    stamp_metadata(rec_ml, "Indra Tiny printed-Latin line recognizer, converted from ONNX to Core ML.", digests["rec.onnx"])
    sess_rec = ort.InferenceSession(str(args.indra_tiny_dir / "rec.onnx"), providers=["CPUExecutionProvider"])
    rec_max = 0.0
    for b, w in [(1, 128), (4, 320), (2, 640)]:
        inp = rng.random((b, 1, 96, w), dtype=np.float32)
        ws = np.array([w - i * 8 for i in range(b)], dtype=np.int64)
        exp_ids, exp_len, exp_log = sess_rec.run(None, {"x": inp, "widths": ws})
        act = rec_ml.predict({"x": inp, "widths": ws.astype(np.int32)})
        assert np.array_equal(act["ids"], exp_ids), "rec ids mismatch"
        assert np.array_equal(act["lengths"], exp_len), "rec lengths mismatch"
        np.testing.assert_allclose(act["logits"], exp_log, atol=1e-4, rtol=0)
        rec_max = max(rec_max, float(np.max(np.abs(act["logits"] - exp_log))))
    rec_ml.save(str(args.resources_dir / "IndraTinyRec.mlpackage"))
    print(f"IndraTinyRec.mlpackage: ids_eq=True len_eq=True max_logits_diff={rec_max:.6g}")

    # 3. Reading order & layout head (order.onnx)
    ord_onnx = onnx.load(str(args.indra_tiny_dir / "order.onnx"))
    N_dim = ct.RangeDim(lower_bound=2, upper_bound=512, default=16)

    @mb.program(
        input_specs=[
            mb.TensorSpec(shape=(1, N_dim.symbol, 16)),
            mb.TensorSpec(shape=(1, N_dim.symbol), dtype=types.bool),
            mb.TensorSpec(shape=(1, N_dim.symbol, 1, 12, 48)),
            mb.TensorSpec(shape=(1, N_dim.symbol)),
        ],
        opset_version=ct.target.macOS14,
    )
    def ord_prog(feats, mask, thumbs, has_img):
        return translate_graph(ord_onnx.graph, {"feats": feats, "mask": mask, "thumbs": thumbs, "has_img": has_img}, ["a", "cls", "same", "tab"])

    ord_ml = ct.convert(
        ord_prog, convert_to="mlprogram", minimum_deployment_target=ct.target.macOS14,
        compute_precision=ct.precision.FLOAT32, compute_units=ct.ComputeUnit.CPU_ONLY,
        inputs=[
            ct.TensorType(name="feats", shape=(1, N_dim, 16), dtype=np.float32),
            ct.TensorType(name="mask", shape=(1, N_dim), dtype=np.float32),
            ct.TensorType(name="thumbs", shape=(1, N_dim, 1, 12, 48), dtype=np.float32),
            ct.TensorType(name="has_img", shape=(1, N_dim), dtype=np.float32),
        ],
    )
    stamp_metadata(ord_ml, "Indra Tiny reading-order model, converted from ONNX to Core ML.", digests["order.onnx"])
    sess_ord = ort.InferenceSession(str(args.indra_tiny_dir / "order.onnx"), providers=["CPUExecutionProvider"])
    ord_max = 0.0
    for n in (5, 24):
        f = rng.random((1, n, 16), dtype=np.float32)
        mk = np.ones((1, n), dtype=bool)
        th = rng.random((1, n, 1, 12, 48), dtype=np.float32)
        hi = np.ones((1, n), dtype=np.float32)
        ea, ec, es, _ = sess_ord.run(None, {"feats": f, "mask": mk, "thumbs": th, "has_img": hi})
        act = ord_ml.predict({"feats": f, "mask": mk.astype(np.float32), "thumbs": th, "has_img": hi})
        for k, exp in [("a", ea), ("cls", ec), ("same", es)]:
            np.testing.assert_allclose(act[k], exp, atol=1e-4, rtol=0)
            ord_max = max(ord_max, float(np.max(np.abs(act[k] - exp))))
    ord_ml.save(str(args.resources_dir / "IndraTinyOrder.mlpackage"))
    print(f"IndraTinyOrder.mlpackage: max_abs_diff={ord_max:.6g}")

    # 4. Vocabulary & pipeline config JSON
    meta = json.loads((args.indra_tiny_dir / "meta.json").read_text())
    vocab = json.loads(meta["vocab"])
    vocab_out = {
        "source": SOURCE,
        "meta_sha256": digests["meta.json"],
        "det_long_side": int(meta["det_long_side"]),
        "rec_height": int(meta["rec_height"]),
        "rec_window": int(meta["rec_window"]),
        "order_thumb_h": 12,
        "order_thumb_w": 48,
        "order_thumbs_interp": str(meta.get("order_thumbs_interp", "linear")),
        "blank": int(vocab["blank"]),
        "chars": list(vocab["chars"]),
    }
    (args.resources_dir / "IndraTinyVocab.json").write_text(json.dumps(vocab_out, ensure_ascii=False, separators=(",", ":")))
    print(f"IndraTinyVocab.json: {len(vocab_out['chars'])} chars")


if __name__ == "__main__":
    main()
