"""A British Piper preset for local JARVIS replies. Build with python -m core.cinematic_voice.

Uses the Piper VCTK 0.92 model, derived from the CSTR VCTK Corpus by
Yamagishi, Veaux and MacDonald (CC BY 4.0). See the README for attribution.
The source weights and installed voices stay outside the checkout.
"""
import hashlib
import json
import os
from pathlib import Path

import numpy as np

MODEL = "en_GB-jarvis-studio-v1"
SOURCE = "en_GB-vctk-medium.onnx"
SPEAKERS = {"p226": 0.24, "p254": 0.38, "p274": 0.23, "p243": 0.15}
CHECKSUMS = {
    SOURCE: "fc3d92d266b1a6c03af2a38215e0eee430ca7fb360f641d7c3dcb17c7670c0f3",
    SOURCE + ".json": "8cc5a7678bf893c35cb6fde5d0812fb7e2b63e1eef54db250afd525277471f2d",
}


def build(folder):
    """Blend speaker embeddings once, without mixing four recordings at playback."""
    import onnx

    for name, expected in CHECKSUMS.items():
        with (folder / name).open("rb") as source:
            if hashlib.file_digest(source, "sha256").hexdigest() != expected:
                raise ValueError(f"Expected the supported Piper VCTK release for {name}.")
    config = json.loads((folder / (SOURCE + ".json")).read_text(encoding="utf-8"))
    model = onnx.load(str(folder / SOURCE), load_external_data=False)
    table = next(t for t in model.graph.initializer if t.name == "emb_g.weight")
    vectors = onnx.numpy_helper.to_array(table).copy()
    ids = config["speaker_id_map"]
    vectors[0] = sum(weight * vectors[ids[key]] for key, weight in SPEAKERS.items())
    table.CopyFrom(onnx.numpy_helper.from_array(vectors, table.name))
    config["speaker_id_map"] = {"jarvis": 0}
    for suffix, data in [(".onnx.json", json.dumps(config).encode()), (".onnx", model.SerializeToString())]:
        target = folder / (MODEL + suffix)
        tmp = target.with_suffix(target.suffix + ".tmp")
        tmp.write_bytes(data)
        tmp.replace(target)


def trim_padding(pcm, rate):
    """Trim only the outside of a phrase. Keep breaths, quiet consonants and internal pauses."""
    hop = max(1, rate // 100)
    if pcm.size < hop * 3:
        return pcm
    frames = pcm[:pcm.size // hop * hop].reshape(-1, hop).astype(np.float32)
    # Measure after high-pass filtering, so slow model drift cannot mask silence.
    power = np.mean(frames * frames, axis=1)
    active = np.flatnonzero(power > min(145 / 32768, np.sqrt(power.max()) * .03) ** 2)
    if not active.size:
        return pcm
    start = max(0, int(active[0]) * hop - round(rate * .045))
    end = min(pcm.size, (int(active[-1]) + 1) * hop + round(rate * .105))
    return pcm[start:end]


def finish(pcm, rate):
    """Keep the Studio speaker and pitch, without doubling the voice with delayed copies."""
    if not pcm.size:
        return pcm
    source = pcm.astype(np.float32) / 32768
    x = np.interp(np.arange(0, len(source), .966), np.arange(len(source)), source)
    n = len(x)
    size = 1 << (n + int(rate * .015) - 1).bit_length()
    hz = np.fft.rfftfreq(size, 1 / rate)
    gain_db = np.interp(hz, [0, 55, 90, 145, 300, 520, 1100, 2200, 3600, 5700, 8500, 11000],
                        [-48, -15, -3, 1.1, -.6, -1.3, 0, 1.4, 1.7, .2, 0, -6])
    dry = np.fft.irfft(np.fft.rfft(x, size) * 10 ** (gain_db / 20), size)[:n]
    dry = trim_padding(dry, rate)
    edge = min(round(rate * .004), dry.size // 2)
    if edge:
        fade = np.linspace(0, 1, edge)
        dry[:edge] *= fade
        dry[-edge:] *= fade[::-1]
    limited = np.tanh(dry * 1.32)
    return (limited * (29500 / max(.75, np.max(np.abs(limited))))).astype("<i2")


if __name__ == "__main__":
    build(Path(os.getenv("LOCALAPPDATA") or Path.home() / ".local" / "share") / "MARK LV" / "voices")
    print("JARVIS voice built. Select /voice jarvis in local mode.")
