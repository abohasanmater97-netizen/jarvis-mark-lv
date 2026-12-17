"""Create a reference photo with SDXS in one local denoising step."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
from shutil import disk_usage

import numpy as np
from PIL import Image

_SOURCES = (
    ("kishanhk/sdxs-unet-u8", "0903101eb523f805fb1189e0e3baa1d1b0e44561", ("unet_int8_u8.onnx",)),
    ("kishanhk/sdxs-512-dreamshaper-onnx", "0f087f64680ac5d14e29e1a7356df2b765bbbb43", ("onnx/vae_decoder.onnx",)),
    ("IDKiro/sdxs-512-0.9", "c332f05f60eb4b453de513be52c2a18c48d8cfe6", ("scheduler/scheduler_config.json",)),
)


def _weights(directory):
    from huggingface_hub import snapshot_download

    for repo, revision, files in _SOURCES:
        if any(not (directory / file).is_file() for file in files):
            snapshot_download(repo, revision=revision, allow_patterns=files, local_dir=directory, token=False)
    return directory


def _prompt_encoding(directory, prompt, threads):
    import openvino as ov
    import openvino_genai as gen

    tokenizer = gen.Tokenizer(directory / "tokenizer")
    encoded = tokenizer.encode(prompt, pad_to_max_length=True, max_length=77, truncation=True)
    core = ov.Core()
    model = directory / "text_encoder" / "openvino_model.xml"
    options = {"INFERENCE_NUM_THREADS": threads}
    if disk_usage(directory).free >= 350_000_000:
        try:
            clip = core.compile_model(model, "CPU", {**options, "CACHE_DIR": str(directory / "clip-cache"),
                                                     "CACHE_MODE": "OPTIMIZE_SIZE"})
        except RuntimeError:
            clip = core.compile_model(model, "CPU", options)
    else:
        clip = core.compile_model(model, "CPU", options)
    return clip({"input_ids": encoded.input_ids.data})["last_hidden_state"].copy()


def _one_step(scheduler, noise):
    """Euler epsilon step for the pinned SDXS trailing schedule."""
    settings = json.loads(scheduler.read_text(encoding="utf-8"))
    expected = ("EulerDiscreteScheduler", "epsilon", "trailing", "scaled_linear")
    keys = ("_class_name", "prediction_type", "timestep_spacing", "beta_schedule")
    if tuple(settings[key] for key in keys) != expected or settings["trained_betas"] is not None:
        raise ValueError("The SDXS scheduler does not match the single-step pipeline.")
    steps = settings["num_train_timesteps"]
    betas = np.linspace(settings["beta_start"]**0.5, settings["beta_end"]**0.5, steps, dtype="f4")**2
    sigma = np.float32(np.sqrt(1 / np.prod(1 - betas) - 1))
    scaled_noise = noise * (sigma / np.sqrt(sigma*sigma + 1))
    return scaled_noise.astype("f4"), np.asarray(steps - 1, dtype="i8"), sigma


def reference_photo(subject, directory: Path, clip_dir: Path, *, threads, overlap=True):
    import onnxruntime as ort
    import openvino as ov
    import openvino_genai as gen
    from core.scene_encoder import load_cpu_model

    directory = _weights(directory)
    prompt = (f"Clean studio product photograph of {subject}. One whole object in frame, "
              "sharp focus, three-quarter front view, isolated on a plain light gray background.")
    model_path = directory / "unet_int8_u8.onnx"
    if overlap:
        with ThreadPoolExecutor(max_workers=1) as executor:
            loading = executor.submit(load_cpu_model, model_path, threads=threads)
            hidden = _prompt_encoding(clip_dir, prompt, min(4, threads))
            unet = loading.result()
            del loading
    else:
        hidden = _prompt_encoding(clip_dir, prompt, min(4, threads))
        unet = load_cpu_model(model_path, threads=threads)
    options = ort.SessionOptions()
    options.intra_op_num_threads = threads
    options.log_severity_level = 3
    providers = ["CPUExecutionProvider"]
    noise = np.array(gen.CppStdGenerator(42).randn_tensor(ov.Shape([1, 4, 64, 64])).data, copy=True)
    sample, timestep, sigma = _one_step(directory / "scheduler" / "scheduler_config.json", noise)
    prediction, = unet.run(None, {"sample": sample, "timestep": timestep, "encoder_hidden_states": hidden})
    del unet
    decoder = ort.InferenceSession(str(directory / "onnx" / "vae_decoder.onnx"),
                                   sess_options=options, providers=providers)
    decoded, = decoder.run(None, {"latent_sample": (noise - prediction) * sigma})
    colors = np.clip(decoded[0].transpose(1, 2, 0) * 0.5 + 0.5, 0, 1)
    return Image.fromarray(np.rint(colors * 255).astype("u1"))
