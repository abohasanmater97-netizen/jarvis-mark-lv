"""Local text and photo reconstruction. Heavy inference runs in a worker process."""
from __future__ import annotations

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

_ONNX_SOURCE = "https://huggingface.co/alegauss/modelado-models/resolve/e2a71ca284483bcfd16426ae830cfbd1dfeb16c4/"
_WEIGHTS = {
    "triposr-encoder": (1675325386, "363bcb6cbe44a144ab478a17f29b01af6378e25d81cdc0e04141b69fdb684008"),
    "triposr-decoder": (173374, "1604a0dc1903eee485d5a388dd2b4bcac8fad484a96010a797d7c1f40583d985"),
    "u2net": (175997641, "8d10d2f3bb75ae3b6d527c77944fc5e7dcd94b29809d47a739a7a728a912b491"),
}
_COMPACT_ENCODER = (433359857, "8a94284bc2c914323e17774a247e47de0dd5b3a6843d026c68b2765c68a67cbd")
_DIFFUSION_ID = "OpenVINO/stable-diffusion-v1-5-int8-ov"
_DIFFUSION_REV = "cb4df51ea6b332962d8df636d6a4e0209c2f51e9"
_THREADS = min(4, os.cpu_count() or 1)
_BUILD = threading.Lock()


def _cache():
    root = Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".cache") / "JARVIS" / "3d-models"
    root.mkdir(parents=True, exist_ok=True)
    return root


def _verified(path, size, sha256):
    if not path.is_file() or path.stat().st_size != size:
        return False
    with path.open("rb") as weight:
        return hashlib.file_digest(weight, "sha256").hexdigest() == sha256


def _weight(name):
    import requests

    size, sha256 = _WEIGHTS[name]
    destination = _cache() / f"{name}-fp32.onnx"
    if _verified(destination, size, sha256):
        return destination
    if name == "triposr-encoder":
        destination = _cache() / "triposr-encoder-int8.onnx"
        size, sha256 = _COMPACT_ENCODER
        if _verified(destination, size, sha256):
            return destination
    if disk_usage(destination.parent).free < size + 128 * 1024 * 1024:
        raise ValueError("There is not enough disk space to download the local reconstruction model.")
    partial = destination.with_suffix(".download")
    digest = hashlib.sha256()
    try:
        with requests.get(_ONNX_SOURCE + destination.name, timeout=(10, 120), stream=True) as reply:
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


def _reference(subject):
    import openvino_genai as ov
    from huggingface_hub import snapshot_download

    directory = _cache() / "sd15-int8"
    components = ("text_encoder", "unet", "vae_decoder")
    if not all((directory / component / "openvino_model.bin").is_file() for component in components):
        snapshot_download(
            _DIFFUSION_ID, revision=_DIFFUSION_REV, local_dir=directory, max_workers=3, token=False,
            allow_patterns=["model_index.json", "scheduler/*.json", "tokenizer/*",
                            "text_encoder/config.json", "text_encoder/openvino_model.*",
                            "unet/config.json", "unet/openvino_model.*",
                            "vae_decoder/config.json", "vae_decoder/openvino_model.*"],
        )
    pipe = ov.Text2ImagePipeline(str(directory), "CPU", INFERENCE_NUM_THREADS=_THREADS)
    prompt = (f"{subject}, professional product photograph, one subject, entire subject in frame, "
              "front three-quarter view, isolated on light gray background, neutral studio lighting")
    image = pipe.generate(
        prompt, height=512, width=512, guidance_scale=7.0, num_inference_steps=16,
        negative_prompt="cropped, text, watermark, collage, multiple views, illustration, scenery, blurry",
        rng_seed=314,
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


def _framed_image(image):
    image.thumbnail((1200, 1200))
    image = image.convert("RGBA")
    alpha = image.getchannel("A")
    if alpha.getextrema() == (255, 255):
        rgb = np.asarray(image.convert("RGB").resize((320, 320)), dtype=np.float32)
        rgb /= max(1.0, float(rgb.max()))
        standardized = (rgb - np.array([.485, .456, .406], dtype="f4")) / np.array([.229, .224, .225], dtype="f4")
        model = _session("u2net")
        input_name = model.get_inputs()[0].name
        output_name = model.get_outputs()[0].name
        mask, = model.run([output_name], {input_name: np.ascontiguousarray(standardized.transpose(2, 0, 1)[None])})
        mask = mask.squeeze()
        span = float(np.ptp(mask))
        if span < 1e-5:
            raise ValueError("I couldn't isolate the subject. Try a clear photo of one object.")
        alpha = Image.fromarray(np.uint8((mask - mask.min()) / span * 255)).resize(image.size, Image.Resampling.BILINEAR)
        image.putalpha(alpha)
    bounds = alpha.point(lambda value: 255 if value >= 120 else 0).getbbox()
    if bounds is None:
        raise ValueError("There is no visible subject in the photo.")
    image = image.crop(bounds)
    image.thumbnail((435, 435), Image.Resampling.LANCZOS)
    if max(image.size) < 435:
        scale = 435 / max(image.size)
        image = image.resize(tuple(max(1, round(axis * scale)) for axis in image.size), Image.Resampling.LANCZOS)
    canvas = Image.new("RGB", (512, 512), (128, 128, 128))
    canvas.paste(image, ((512 - image.width) // 2, (512 - image.height) // 2), image)
    pixels = np.asarray(canvas, dtype="f4") / 255
    return np.ascontiguousarray(pixels.transpose(2, 0, 1)[None])


def _reconstruct(image):
    from fast_simplification import simplify
    from skimage.measure import marching_cubes
    import trimesh

    pixels = _framed_image(image)
    encoder = _session("triposr-encoder")
    planes, = encoder.run(None, {"image": pixels})
    del encoder
    decoder = _session("triposr-decoder")
    edge = 160
    radius = 0.87
    step = 2 * radius / (edge - 1)
    density = np.empty(edge ** 3, dtype="f4")
    for start in range(0, len(density), 65536):
        stop = min(start + 65536, len(density))
        coordinates = np.unravel_index(np.arange(start, stop), (edge, edge, edge))
        points = np.column_stack(coordinates).astype("f4") * step - radius
        density[start:stop], = decoder.run(["density"], {"triplane": planes, "points": points})
    voxels = density.reshape((edge, edge, edge))
    voxels[[0, -1], :, :] = voxels[:, [0, -1], :] = voxels[:, :, [0, -1]] = 0
    if not np.isfinite(voxels).all() or voxels.max() <= 25:
        raise ValueError("Reconstruction found no solid surface. Try a clearer photo or a simpler subject.")
    vertices, triangles, _, _ = marching_cubes(voxels, level=25, spacing=(step, step, step), allow_degenerate=False)
    vertices -= radius
    if len(triangles) > 35000:
        vertices, triangles = simplify(np.ascontiguousarray(vertices, dtype="f8"),
                                       np.ascontiguousarray(triangles, dtype="int32"), target_count=35000)
    mesh = trimesh.Trimesh(vertices, triangles, process=False)
    mesh.fix_normals(multibody=True)
    points = np.ascontiguousarray(mesh.vertices, dtype="f4")
    colors, = decoder.run(["color"], {"triplane": planes, "points": points})
    return points, np.asarray(mesh.faces, dtype="i4"), np.asarray(mesh.vertex_normals, dtype="f4"), np.clip(colors, 0, 1)


def create_scene(subject, *, image_path=None):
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
            command = {"subject": subject, "photo": str(image_path) if image_path else None, "output": output}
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
        image = _photo(Path(job["photo"])) if job["photo"] else _reference(job["subject"])
        vertices, triangles, normals, colors = _reconstruct(image)
        np.savez(job["output"], vertices=vertices, triangles=triangles, normals=normals, colors=colors)
    except ImportError:
        print("ERROR: Install JARVIS's detailed 3D dependencies from requirements-3d.txt.")
        return 1
    except (ValueError, OSError) as exc:
        reason = str(exc) if type(exc) is ValueError else "The reconstruction could not read the photo or its model files."
        print(f"ERROR: {reason}")
        return 1
    except Exception as exc:
        print(f"ERROR: The local reconstruction engine could not finish ({type(exc).__name__}).")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(_worker())
