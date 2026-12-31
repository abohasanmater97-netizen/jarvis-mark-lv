"""Offline screen category estimates. Only predefined labels leave this module."""
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "config" / "models" / "clip"
REVISION = "6b7c523703ae26e39be4b03774966f8571c7f523"
# SHA-256 of the public vocabulary in the pinned CLIP release.
VOCAB_SHA256 = "f7f3b7af117d467b58374797691a6438d3e6b9e9cef800dfd5dced7f697a90cd"
FILES = {
    "tokenizer.json": VOCAB_SHA256,
    "onnx/vision_model_quantized.onnx": "583fd1110a514667812fee7d684952aaf82a99b959760c8d7dca7e0ab9839299",
    "onnx/text_model_quantized.onnx": "73baab855d406190da9faa498cfedf65f15cf309f4cc7385b7b032e6d08e5c3a",
}


def installed():
    return all((ROOT / Path(name).name).is_file() for name in FILES)


def checked(name, content):
    if hashlib.sha256(content).hexdigest() != FILES[name]:
        raise ValueError("Invalid local CLIP artifact")
    return content


def install():
    """Explicit provisioning only. Never called by the observer."""
    import requests

    ROOT.mkdir(parents=True, exist_ok=True)
    for name, checksum in FILES.items():
        target = ROOT / Path(name).name
        if target.is_file() and hashlib.sha256(target.read_bytes()).hexdigest() == checksum:
            continue
        url = f"https://huggingface.co/Xenova/clip-vit-base-patch32/resolve/{REVISION}/{name}"
        response = requests.get(url, timeout=(15, 150))
        response.raise_for_status()
        tmp = target.with_suffix(".part")
        tmp.write_bytes(checked(name, response.content))
        tmp.replace(target)


LABELS = (
    "a code editor with source code",
    "a spreadsheet of numbers in rows and columns",
    "a presentation slide",
    "a text document",
    "a street map",
    "a three dimensional CAD model",
    "a circuit board layout",
    "a music player",
    "a messaging conversation",
    "a video editing timeline",
    "a calendar",
    "a web search results page",
    "a dashboard with live system metrics",
    "a terminal with command output",
    "a desktop with icons",
    "a video game",
    "a photograph",
    "a blank screen",
)


def _normalise(vectors):
    import numpy as np

    return vectors / np.maximum(np.linalg.norm(vectors, axis=1, keepdims=True), 1e-8)


class ScreenClassifier:
    """One CPU session per active watch. Discard the text encoder after setup."""

    def __init__(self):
        import numpy as np
        import onnxruntime as ort
        from tokenizers import Tokenizer

        def load(name):
            return checked(name, (ROOT / Path(name).name).read_bytes())

        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        options.inter_op_num_threads = 1
        options.add_session_config_entry("session.intra_op.allow_spinning", "0")

        def model(kind):
            return ort.InferenceSession(load(f"onnx/{kind}_model_quantized.onnx"),
                                        sess_options=options, providers=["CPUExecutionProvider"])

        tok = Tokenizer.from_str(load("tokenizer.json").decode())
        tok.enable_padding(pad_id=49407, pad_token="<|endoftext|>")
        prompts = tok.encode_batch(["a screenshot of " + name for name in LABELS])
        ids = np.asarray([item.ids for item in prompts], dtype=np.int64)
        self.labels = _normalise(model("text").run(["text_embeds"], {"input_ids": ids})[0])
        self.vision = model("vision")

    def scores(self, frame):
        import cv2
        import numpy as np

        h, w = frame.shape[:2]
        edge = min(w, h)
        x, y = (w - edge) // 2, (h - edge) // 2
        crop = frame[y:y+edge, x:x+edge, :3]
        pixels = cv2.resize(crop, (224, 224), interpolation=cv2.INTER_AREA)
        rgb = pixels[:, :, ::-1].astype(np.float32) / 255
        rgb -= (.48145466, .45782750, .40821073)
        rgb /= (.26862954, .26130258, .27577711)
        features = self.vision.run(["image_embeds"], {"pixel_values": rgb.transpose(2, 0, 1)[None]})[0]
        return self.labels @ _normalise(features)[0]

    def classify(self, frame):
        scores = self.scores(frame)
        second, best = scores.argsort()[-2:]
        if scores[best] < .27 or scores[best] - scores[second] < .012 or best == len(LABELS) - 1:
            return ""
        return LABELS[best]


if __name__ == "__main__":
    install()
