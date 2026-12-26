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


def finish(pcm, rate):
    """Keep the centre voice clear and add a quiet, short, modulated reflection."""
    if not pcm.size:
        return pcm
    source = pcm.astype(np.float32) / 32768
    # Ease the pitch down just over half a semitone. A gentle presence lift
    # keeps consonants intelligible on the laptop's small speakers.
    x = np.interp(np.arange(0, len(source), 0.966), np.arange(len(source)), source)
    n = len(x)
    size = 1 << (n + int(rate * .15) - 1).bit_length()
    hz = np.fft.rfftfreq(size, 1 / rate)
    gain_db = np.interp(hz, [0, 55, 90, 145, 300, 520, 1100, 2200, 3600, 5700, 8500, 11000],
                        [-48, -15, -3, 1.4, -1, -1.7, 0, 2.4, 2.7, .2, 1, -6])
    dry = np.fft.irfft(np.fft.rfft(x, size) * 10 ** (gain_db / 20), size)[:n]
    mixed = np.pad(dry, (0, round(rate * .14)))
    t = np.arange(len(mixed)) / rate
    indices = np.arange(n)
    for delay_ms, level, frequency in ((9, .145, .6), (17, .105, .87), (34, .065, 1.1),
                                       (53, .045, .24), (81, .031, .77), (116, .018, .44)):
        delay = (delay_ms + .9 * np.sin(2 * np.pi * frequency * t)) / 1000
        mixed += level * np.interp((t - delay) * rate, indices, dry, left=0, right=0)
    limited = np.tanh(mixed * 1.55)
    return (limited * (30000 / max(.75, np.max(np.abs(limited))))).astype("<i2")


if __name__ == "__main__":
    build(Path(os.getenv("LOCALAPPDATA") or Path.home() / ".local" / "share") / "MARK LV" / "voices")
    print("JARVIS voice built. Select /voice jarvis in local mode.")
