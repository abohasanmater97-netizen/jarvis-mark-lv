"""Local text and photo reconstruction. Heavy inference runs in a worker process."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
from shutil import disk_usage
import subprocess
import sys
from tempfile import TemporaryDirectory
from textwrap import shorten
import threading

import numpy as np
from PIL import Image, ImageOps

from core.scene_data import Part, Scene, Surface
from core.scene_geometry import finish_reconstruction, mesh_normals

_ONNX_SOURCE = "https://huggingface.co/alegauss/modelado-models/resolve/e2a71ca284483bcfd16426ae830cfbd1dfeb16c4/"
_WEIGHTS = {
    "triposr-encoder": (1675325386, "363bcb6cbe44a144ab478a17f29b01af6378e25d81cdc0e04141b69fdb684008"),
    "triposr-decoder": (173374, "1604a0dc1903eee485d5a388dd2b4bcac8fad484a96010a797d7c1f40583d985"),
    "u2net": (175997641, "8d10d2f3bb75ae3b6d527c77944fc5e7dcd94b29809d47a739a7a728a912b491"),
}
_COMPACT_ENCODER = (433359857, "8a94284bc2c914323e17774a247e47de0dd5b3a6843d026c68b2765c68a67cbd")
_COMPACT_MASK = (4574861, "309c8469258dda742793dce0ebea8e6dd393174f89934733ecc8b14c76f4ddd8")
_DIFFUSION_ID = "dunegym/openvino-models"
_DIFFUSION_REV = "461c742a2f2ba17de379c0bd202863cb663077cb"
_DIFFUSION_SUBDIR = "image/SD-Turbo/int8"
_THREADS = min(4, os.cpu_count() or 1)
_BUILD = threading.Lock()
_SURFACE_LEVEL = 25.0


def _cache():
    root = Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".cache") / "JARVIS" / "3d-models"
    root.mkdir(parents=True, exist_ok=True)
    return root


def _verified(path, size, sha256):
    if not path.is_file():
        return False
    status = path.stat()
    if status.st_size != size:
        return False
    # The model cache is private to this installation. Verify a downloaded
    # model once and rehash if its file metadata changes.
    stamp = path.with_suffix(".verified")
    identity = f"{status.st_ino}:{status.st_mtime_ns}:{status.st_ctime_ns}:{size}:{sha256}"
    try:
        if stamp.read_text(encoding="ascii") == identity:
            return True
    except (OSError, UnicodeError):
        pass
    with path.open("rb") as weight:
        digest = hashlib.file_digest(weight, "sha256").hexdigest()
    if digest != sha256 or path.stat().st_mtime_ns != status.st_mtime_ns:
        return False
    try:
        stamp.write_text(identity, encoding="ascii")
    except OSError:
        pass
    return True


def _weight(name):
    import requests

    if name == "u2netp":
        destination = _cache() / "u2netp.onnx"
        size, sha256 = _COMPACT_MASK
        url = "https://github.com/danielgatis/rembg/releases/download/v0.0.0/u2netp.onnx"
    elif name == "triposr-encoder":
        destination = _cache() / f"{name}-int8.onnx"
        size, sha256 = _COMPACT_ENCODER
        url = _ONNX_SOURCE + destination.name
    else:
        destination = _cache() / f"{name}-fp32.onnx"
        size, sha256 = _WEIGHTS[name]
        url = _ONNX_SOURCE + destination.name
    if _verified(destination, size, sha256):
        return destination
    if name == "triposr-encoder":
        full = _cache() / f"{name}-fp32.onnx"
        if _verified(full, *_WEIGHTS[name]):
            return full
    if disk_usage(destination.parent).free < size + 128 * 1024 * 1024:
        raise ValueError("There is not enough disk space to download the local reconstruction model.")
    partial = destination.with_suffix(".download")
    digest = hashlib.sha256()
    try:
        with requests.get(url, timeout=(10, 120), stream=True) as reply:
            reply.raise_for_status()
            with partial.open("wb") as output:
                for chunk in reply.iter_content(1024 * 1024):
                    output.write(chunk)
                    digest.update(chunk)
                    if output.tell() > size:
                        raise ValueError("A local 3D weight download exceeded its expected size.")
        if partial.stat().st_size != size or digest.hexdigest() != sha256:
            raise ValueError("Could not verify the downloaded 3D weights.")
        partial.replace(destination)
    finally:
        partial.unlink(missing_ok=True)
    return destination


def _session(name):
    import onnxruntime as ort

    options = ort.SessionOptions()
    options.intra_op_num_threads = _THREADS
    return ort.InferenceSession(str(_weight(name)), sess_options=options, providers=["CPUExecutionProvider"])


def _diffusion_directory(*components):
    from huggingface_hub import snapshot_download

    cache = _cache() / "sd-turbo-int8"
    directory = cache / _DIFFUSION_SUBDIR
    required = [f"{component}/openvino_model.{extension}" for component in components for extension in ("bin", "xml")]
    required.extend(("model_index.json", "scheduler/scheduler_config.json", "tokenizer/openvino_tokenizer.xml"))
    if not all((directory / file).is_file() for file in required):
        patterns = ["model_index.json", "scheduler/*", "tokenizer/*"]
        patterns.extend(f"{component}/*" for component in components)
        snapshot_download(
            _DIFFUSION_ID, revision=_DIFFUSION_REV, local_dir=cache, max_workers=3, token=False,
            allow_patterns=[f"{_DIFFUSION_SUBDIR}/{pattern}" for pattern in patterns],
        )
    return directory


def _reference(subject):
    import openvino_genai as ov

    directory = _diffusion_directory("text_encoder", "unet", "vae_decoder")
    size, guidance = 512, 0.0
    pipe = ov.Text2ImagePipeline(directory)
    pipe.reshape(1, size, size, guidance)
    pipe.compile("CPU", INFERENCE_NUM_THREADS=_THREADS)
    prompt = (f"Studio product photograph of {subject}. Whole object in frame, sharp focus, "
              "front three-quarter view on a plain light gray backdrop.")
    image = pipe.generate(
        prompt, height=size, width=size, guidance_scale=guidance, num_inference_steps=2, rng_seed=42,
    )
    return Image.fromarray(np.array(image.data[0], copy=True))


def _photo(path):
    if path.suffix.casefold() not in {".jpg", ".jpeg", ".png", ".webp"} or not path.is_file():
        raise ValueError("Attach a JPG, PNG or WebP photo to the dashboard first.")
    if path.stat().st_size > 20_000_000:
        raise ValueError("Choose a photo under 20 MB.")
    with Image.open(path) as original:
        if original.width * original.height > 30_000_000:
            raise ValueError("Resize the photo to under 30 megapixels.")
        return ImageOps.exif_transpose(original).convert("RGBA")


def _framed_image(image, *, size=512, mask_model="u2netp"):
    image.thumbnail((1200, 1200))
    image = image.convert("RGBA")
    alpha = image.getchannel("A")
    if alpha.getextrema() == (255, 255):
        rgb = np.asarray(image.convert("RGB").resize((320, 320)), dtype=np.float32)
        rgb /= max(1.0, float(rgb.max()))
        standardized = (rgb - np.array([.485, .456, .406], dtype="f4")) / np.array([.229, .224, .225], dtype="f4")
        model = _session(mask_model)
        input_name = model.get_inputs()[0].name
        output_name = model.get_outputs()[0].name
        mask, = model.run([output_name], {input_name: np.ascontiguousarray(standardized.transpose(2, 0, 1)[None])})
        mask = mask.squeeze()
        span = float(np.ptp(mask))
        if span < 1e-5:
            if mask_model == "u2netp":
                return _framed_image(image, size=size, mask_model="u2net")
            raise ValueError("I couldn't isolate the subject. Try a clear photo of one object.")
        alpha = Image.fromarray(np.uint8((mask - mask.min()) / span * 255)).resize(image.size, Image.Resampling.BILINEAR)
        image.putalpha(alpha)
    bounds = alpha.point(lambda value: 255 if value >= 120 else 0).getbbox()
    if bounds is None:
        raise ValueError("There is no visible subject in the photo.")
    image = image.crop(bounds)
    foreground = round(size * 0.85)
    image.thumbnail((foreground, foreground), Image.Resampling.LANCZOS)
    if max(image.size) < foreground:
        scale = foreground / max(image.size)
        image = image.resize(tuple(max(1, round(axis * scale)) for axis in image.size), Image.Resampling.LANCZOS)
    canvas = Image.new("RGB", (size, size), (128, 128, 128))
    canvas.paste(image, ((size - image.width) // 2, (size - image.height) // 2), image)
    pixels = np.asarray(canvas, dtype="f4") / 255
    return np.ascontiguousarray(pixels.transpose(2, 0, 1)[None])


def _sample_density(decoder, planes, positions, edge, step, radius):
    density = np.empty(len(positions), dtype="f4")
    for start in range(0, len(positions), 65536):
        stop = min(start + 65536, len(positions))
        coordinates = np.unravel_index(positions[start:stop], (edge, edge, edge))
        points = np.column_stack(coordinates).astype("f4") * step - radius
        density[start:stop], = decoder.run(["density"], {"triplane": planes, "points": points})
    return density


def _surface_density(decoder, planes, edge, step, radius):
    from scipy.ndimage import maximum_filter, minimum_filter

    # Classify every second grid point first. Refine cells around the isosurface
    # with a density margin and a neighboring cell to preserve thin features.
    samples = np.r_[np.arange(0, edge - 1, 2), edge - 1]
    coarse_indices = (samples[:, None, None] * edge + samples[None, :, None]) * edge + samples
    coarse_shape = coarse_indices.shape
    coarse = _sample_density(decoder, planes, coarse_indices.ravel(), edge, step, radius).reshape(coarse_shape)
    cell_high = maximum_filter(coarse, size=2, origin=-1)[:-1, :-1, :-1]
    cell_low = minimum_filter(coarse, size=2, origin=-1)[:-1, :-1, :-1]
    active = (cell_high >= _SURFACE_LEVEL - 6) & (cell_low <= _SURFACE_LEVEL + 6)
    if not active.any() or coarse.max() <= _SURFACE_LEVEL:
        return _sample_density(decoder, planes, np.arange(edge ** 3), edge, step, radius).reshape((edge,) * 3)

    active = maximum_filter(active, size=3)
    cell = (np.arange(edge) // 2).clip(max=len(samples) - 2)
    refine = maximum_filter(active[np.ix_(cell, cell, cell)], size=2)
    already_sampled = np.ix_(samples, samples, samples)
    refine[already_sampled] = False
    closest = np.arange(edge) // 2
    closest[-1] = len(samples) - 1
    volume = coarse[np.ix_(closest, closest, closest)]
    positions = np.flatnonzero(refine)
    volume.flat[positions] = _sample_density(decoder, planes, positions, edge, step, radius)
    return volume


def _prepare_encoder(image_size, grid):
    from core.scene_encoder import compact_encoder, load_cpu_model

    source = _weight("triposr-encoder")
    if not source.stem.endswith("-int8"):
        image_size, grid = 512, 32
    if grid != 32:
        try:
            source = compact_encoder(source, image_size=image_size, grid=grid)
        except ImportError:
            image_size, grid = 512, 32
    encoder = load_cpu_model(source, threads=min(6, os.cpu_count() or 1), cache=grid != 32)
    return encoder, image_size, grid


def _triplane(image, prepared):
    import cv2

    encoder, image_size, grid = prepared
    pixels = _framed_image(image, size=image_size, mask_model="u2net" if grid == 32 else "u2netp")
    planes, = encoder.run(None, {"image": pixels})
    if grid == 32:
        return planes
    layers = [cv2.resize(layer, (64, 64), interpolation=cv2.INTER_CUBIC)
              for layer in planes.reshape(-1, 2 * grid, 2 * grid)]
    return np.stack(layers).reshape(1, 3, 40, 64, 64)


def _reconstruct(image, *, image_size=320, grid=24, prepared=None):
    from fast_simplification import simplify
    from skimage.measure import marching_cubes

    if prepared is None:
        prepared = _prepare_encoder(image_size, grid)
    grid = prepared[2]
    planes = _triplane(image, prepared)
    del prepared
    decoder = _session("triposr-decoder")
    edge = 160
    radius = 0.87
    step = 2 * radius / (edge - 1)
    voxels = _surface_density(decoder, planes, edge, step, radius)
    voxels[[0, -1], :, :] = voxels[:, [0, -1], :] = voxels[:, :, [0, -1]] = 0
    if not np.isfinite(voxels).all() or voxels.max() <= _SURFACE_LEVEL:
        if grid != 32:
            return _reconstruct(image, image_size=512, grid=32)
        raise ValueError("Reconstruction found no solid surface. Try a clearer photo or a simpler subject.")
    vertices, triangles, _, _ = marching_cubes(voxels, level=_SURFACE_LEVEL, spacing=(step, step, step),
                                              gradient_direction="ascent", allow_degenerate=False)
    vertices -= radius
    vertices, triangles, rejected = finish_reconstruction(vertices, triangles, voxel_size=step)
    if rejected > 0.08 and grid != 32:
        return _reconstruct(image, image_size=512, grid=32)
    if len(triangles) > 35000:
        vertices, triangles = simplify(np.ascontiguousarray(vertices, dtype="f8"),
                                       np.ascontiguousarray(triangles, dtype="int32"), target_count=35000)
    points = np.ascontiguousarray(vertices, dtype="f4")
    triangles = np.ascontiguousarray(triangles, dtype="i4")
    colors, = decoder.run(["color"], {"triplane": planes, "points": points})
    return points, triangles, mesh_normals(points, triangles), np.clip(colors, 0, 1)


def create_scene(subject, *, image_path=None, full_detail=False):
    subject = " ".join(str(subject or "").split())
    if not (subject or image_path) or len(subject) > 500:
        raise ValueError("Give me a subject in 500 characters or fewer, or attach a photo.")
    if image_path:
        image_path = Path(image_path).resolve()
    if not _BUILD.acquire(blocking=False):
        raise RuntimeError("A detailed 3D model is already being built.")
    try:
        with TemporaryDirectory(prefix="jarvis-3d-") as work:
            output = str(Path(work) / "surface.npz")
            command = {"subject": subject, "photo": str(image_path) if image_path else None, "output": output,
                       "full_detail": full_detail}
            interpreter = Path(sys.executable)
            if interpreter.name.casefold() == "pythonw.exe":
                interpreter = interpreter.with_name("python.exe")
            process = subprocess.run(
                [str(interpreter), "-B", "-X", "utf8", "-m", "core.scene_reconstruction"],
                input=json.dumps(command), capture_output=True, encoding="utf-8", timeout=1800,
                cwd=Path(__file__).resolve().parents[1], creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            if process.returncode:
                error = next((line.removeprefix("ERROR: ") for line in process.stdout.splitlines()
                              if line.startswith("ERROR: ")), None)
                raise RuntimeError(error or "The local 3D worker stopped before finishing.")
            with np.load(output, allow_pickle=False) as result:
                surface = Surface(*(result[key] for key in ("vertices", "triangles", "normals", "colors")))
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("The local 3D job timed out.") from exc
    finally:
        _BUILD.release()
    low, high = surface.vertices.min(axis=0), surface.vertices.max(axis=0)
    scale = 5.0 / max(float(max(high - low)), 1e-3)
    surface.vertices[:] = (surface.vertices - (high + low) / 2) * scale
    size = np.maximum((high - low) * scale, 0.015)
    title = shorten(subject, width=72, placeholder="…") or "Photo reconstruction"
    source = ("Reconstructed locally from the attached photo. Hidden surfaces are estimated." if image_path else
              "Reconstructed locally from an image generated for your description. Shapes and proportions are estimated.")
    part = Part("subject", title, width=float(size[0]), depth=float(size[1]), height=float(size[2]),
                detail=f"{len(surface.triangles):,} triangles. {source}")
    return Scene(title, source, (part,), view=(-15, 13), surfaces=((part.id, surface),))


def _worker():
    try:
        job = json.load(sys.stdin)
        if job.get("full_detail"):
            image = _photo(Path(job["photo"])) if job["photo"] else _reference(job["subject"])
            vertices, triangles, normals, colors = _reconstruct(image, image_size=512, grid=32)
        elif job["photo"]:
            vertices, triangles, normals, colors = _reconstruct(_photo(Path(job["photo"])))
        else:
            vertices, triangles, normals, colors = _text_mesh(job["subject"])
        np.savez(job["output"], vertices=vertices, triangles=triangles, normals=normals, colors=colors)
    except ImportError:
        print("ERROR: Install JARVIS's detailed 3D dependencies from requirements-3d.txt.")
        return 1
    except MemoryError:
        print("ERROR: Windows ran out of available memory while building the 3D model.")
        return 1
    except (ValueError, OSError) as exc:
        reason = str(exc) if type(exc) is ValueError else "The reconstruction could not read the photo or its model files."
        print(f"ERROR: {reason}")
        return 1
    except Exception as exc:
        print(f"ERROR: The local reconstruction engine could not finish ({type(exc).__name__}).")
        return 1
    return 0


def _text_mesh(subject):
    import psutil

    from core.scene_reference import reference_photo

    def render_reference(overlap):
        return reference_photo(subject, _cache() / "sdxs-onnx", _diffusion_directory("text_encoder"),
                               threads=min(6, os.cpu_count() or 1), overlap=overlap)

    def out_of_memory(error):
        return isinstance(error, MemoryError) or any(
            marker in str(error).casefold() for marker in ("out of memory", "bad_alloc", "not enough memory"))

    image = None
    prepared = None
    try:
        if psutil.virtual_memory().available >= 5 * 1024 ** 3:
            try:
                # Warm the reconstruction graph while the reference image renders.
                with ThreadPoolExecutor(max_workers=1) as executor:
                    encoder = executor.submit(_prepare_encoder, 256, 20)
                    try:
                        image = render_reference(overlap=True)
                        prepared = encoder.result()
                    finally:
                        del encoder
            except (MemoryError, RuntimeError, OSError) as exc:
                # Retry with only one model in memory at a time.
                if not out_of_memory(exc):
                    raise
        if image is None:
            image = render_reference(overlap=False)
    except (ImportError, RuntimeError, ValueError, OSError) as exc:
        if out_of_memory(exc):
            raise MemoryError from exc
        return _reconstruct(_reference(subject), image_size=512, grid=32)
    return _reconstruct(image, image_size=256, grid=20, prepared=prepared)


if __name__ == "__main__":
    sys.exit(_worker())
