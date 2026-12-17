"""Resize TripoSR's learned query grid locally and reuse its verified weights."""
from __future__ import annotations

from io import BytesIO
import hashlib
from mmap import ACCESS_READ, mmap
import os
from pathlib import Path
from shutil import disk_usage
from tempfile import TemporaryDirectory


def _read_varint(data, offset):
    value = shift = 0
    while True:
        byte = data[offset]
        offset += 1
        value |= (byte & 127) << shift
        if byte < 128:
            return value, offset
        shift += 7
        if shift > 63:
            raise ValueError("Invalid ONNX field length.")


def _write_varint(value):
    encoded = bytearray()
    while value >= 128:
        encoded.append((value & 127) | 128)
        value >>= 7
    encoded.append(value)
    return encoded


def _fields(data, offset, end):
    while offset < end:
        start = offset
        tag, offset = _read_varint(data, offset)
        payload = offset
        wire = tag & 7
        if wire == 0:
            _, offset = _read_varint(data, offset)
        elif wire == 1:
            offset += 8
        elif wire == 2:
            length, payload = _read_varint(data, offset)
            offset = payload + length
        elif wire == 5:
            offset += 4
        else:
            raise ValueError("Unsupported ONNX field type.")
        if offset > end:
            raise ValueError("Incomplete ONNX field.")
        yield tag >> 3, start, payload, offset


def _external_initializer(blob, start, end, source_name):
    from onnx import TensorProto
    from onnx.external_data_helper import set_external_data

    # TensorProto.raw_data is field 9. Keep small constants and the positional
    # queries inline. Other initializers can read their bytes from the original
    # ONNX file, so preparing the smaller graph takes neither a second copy
    # of the model on disk nor a full weight allocation in memory.
    for field, tag, data, stop in _fields(blob, start, end):
        if field == 9 and stop - data > 16384:
            tensor = TensorProto.FromString(blob[start:tag] + blob[stop:end])
            if tensor.name == "onnx::Expand_5229":
                break
            tensor.raw_data = b""
            set_external_data(tensor, location=source_name, offset=data, length=stop - data)
            tensor.ClearField("raw_data")
            return tensor.SerializeToString()
    return blob[start:end]


def _load_header(source):
    from onnx import load_model_from_string

    with source.open("rb") as model_file, mmap(model_file.fileno(), 0, access=ACCESS_READ) as blob:
        header = BytesIO()
        for field, start, payload, end in _fields(blob, 0, len(blob)):
            if field != 7:  # ModelProto.graph
                header.write(blob[start:end])
                continue
            graph = BytesIO()
            for child, left, data, right in _fields(blob, payload, end):
                if child == 5:  # GraphProto.initializer
                    tensor = _external_initializer(blob, data, right, source.name)
                    graph.write(b"\x2a" + _write_varint(len(tensor)) + tensor)
                else:
                    graph.write(blob[left:right])
            encoded = graph.getvalue()
            header.write(b"\x3a" + _write_varint(len(encoded)) + encoded)
    return load_model_from_string(header.getvalue())


def compact_encoder(source, *, image_size, grid):
    """Build a small ONNX header beside the original pinned INT8 encoder."""
    target = source.with_name(f"{source.stem}-compact-v1-{image_size}-{grid}.onnx")
    if target.is_file():
        return target
    import cv2
    import numpy as np
    import onnx
    from onnx import numpy_helper

    model = _load_header(source)
    graph = model.graph
    tokens = 3 * grid * grid
    planes = 2 * grid
    changes = {
        "/image_tokenizer/Constant_2": ([1, 3, 512, 512], [1, 3, image_size, image_size]),
        "/image_tokenizer/model/embeddings/Constant_10": ([32, 32], [image_size // 16] * 2),
        "/tokenizer/Constant_3": ([1, 1024, 3072], [1, 1024, tokens]),
        "/backbone/Constant": ([1, 3072, 1024], [1, tokens, 1024]),
        "/backbone/Constant_1": ([1, 3072, 1024], [1, tokens, 1024]),
        "/Constant_2": ([1, 1024, 3, 32, 32], [1, 1024, 3, grid, grid]),
        "/post_processor/Constant": ([3, 1024, 32, 32], [3, 1024, grid, grid]),
        "/post_processor/Constant_1": ([1, 3, 40, 64, 64], [1, 3, 40, planes, planes]),
    }
    for node in graph.node:
        if node.name not in changes:
            continue
        before, after = changes.pop(node.name)
        tensor = node.attribute[0].t
        original = numpy_helper.to_array(tensor)
        if original.tolist() != before:
            raise ValueError("TripoSR encoder does not match the verified compact layout.")
        tensor.CopyFrom(numpy_helper.from_array(np.asarray(after, dtype=original.dtype)))
    if changes:
        raise ValueError("TripoSR encoder is missing compact layout constants.")
    queries = next(tensor for tensor in graph.initializer if tensor.name == "onnx::Expand_5229")
    positions = numpy_helper.to_array(queries).reshape(3072, 32, 32)
    resized = [cv2.resize(layer, (grid, grid), interpolation=cv2.INTER_CUBIC) for layer in positions]
    queries.CopyFrom(numpy_helper.from_array(np.stack(resized).reshape(1, 3, 1024, grid, grid), name=queries.name))
    for dim in graph.input[0].type.tensor_type.shape.dim[-2:]:
        dim.dim_value = image_size
    for dim in graph.output[0].type.tensor_type.shape.dim[-2:]:
        dim.dim_value = planes
    graph.ClearField("value_info")
    with TemporaryDirectory(prefix="compact-encoder-", dir=source.parent) as directory:
        working = Path(directory) / target.name
        onnx.save(model, working)
        working.replace(target)
    return target


def load_cpu_model(path, *, threads, cache=True):
    """Reuse ONNX Runtime's compiled graph after the first run on this PC."""
    import onnxruntime as ort

    options = ort.SessionOptions()
    options.intra_op_num_threads = threads
    options.log_severity_level = 3
    hardware = os.environ.get("PROCESSOR_IDENTIFIER", "")
    identity = hashlib.sha256(f"{ort.__version__}:{hardware}".encode()).hexdigest()[:12]
    cached = path.with_suffix(f".{identity}.ort")
    providers = ["CPUExecutionProvider"]
    if cached.is_file():
        try:
            return ort.InferenceSession(str(cached), sess_options=options, providers=providers)
        except Exception:
            # A runtime update or an interrupted cache write should leave the
            # original model usable.
            pass
    if not cache or disk_usage(path.parent).free < 1_200_000_000:
        return ort.InferenceSession(str(path), sess_options=options, providers=providers)
    try:
        with TemporaryDirectory(prefix="scene-runtime-", dir=path.parent) as directory:
            compiled = Path(directory) / cached.name
            options.optimized_model_filepath = str(compiled)
            session = ort.InferenceSession(str(path), sess_options=options, providers=providers)
            compiled.replace(cached)
            return session
    except Exception:
        options.optimized_model_filepath = ""
        return ort.InferenceSession(str(path), sess_options=options, providers=providers)
