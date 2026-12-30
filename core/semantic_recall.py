"""Offline MiniLM sentence embeddings. Loading a model never triggers a download."""

import hashlib
import threading
from functools import lru_cache
from pathlib import Path

import numpy as np

from core.personal_memory import sensitive

ROOT = Path(__file__).resolve().parents[1] / "config" / "models" / "minilm"
REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
# Public SHA-256 checksums for the pinned MiniLM release.
VOCAB_SHA256 = "be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037"
FILES = {
    "tokenizer.json": VOCAB_SHA256,
    "onnx/model_quint8_avx2.onnx": "b941bf19f1f1283680f449fa6a7336bb5600bdcd5f84d10ddc5cd72218a0fd21",
}
_LOCK = threading.Lock()


def checked(name, data):
    if hashlib.sha256(data).hexdigest() != FILES[name]:
        raise ValueError("Unexpected MiniLM artifact")
    return data


def install():
    """Explicit one-time download. No queries or conversation data leave the PC."""
    import requests

    ROOT.mkdir(parents=True, exist_ok=True)
    for name in FILES:
        target = ROOT / Path(name).name
        url = f"https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/resolve/{REVISION}/{name}"
        response = requests.get(url, timeout=60)
        response.raise_for_status()
        tmp = target.with_suffix(".part")
        tmp.write_bytes(checked(name, response.content))
        tmp.replace(target)


@lru_cache(maxsize=1)
def _model():
    import onnxruntime as ort
    from tokenizers import Tokenizer

    tokenizer, weights = [checked(name, (ROOT / Path(name).name).read_bytes()) for name in FILES]
    tokens = Tokenizer.from_str(tokenizer.decode())
    tokens.enable_truncation(max_length=160)
    tokens.enable_padding(pad_id=0, pad_token="[PAD]")
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    options.inter_op_num_threads = 1
    return tokens, ort.InferenceSession(weights, options, providers=["CPUExecutionProvider"])


def embed(texts):
    tokenizer, model = _model()
    batch = tokenizer.encode_batch(texts)
    inputs = {
        name: np.array([getattr(item, source) for item in batch], dtype=np.int64)
        for name, source in (
            ("input_ids", "ids"),
            ("attention_mask", "attention_mask"),
            ("token_type_ids", "type_ids"),
        )
    }
    features = model.run(None, inputs)[0]
    vectors = (features * inputs["attention_mask"][:, :, None]).sum(axis=1)
    return (vectors / np.maximum(np.linalg.norm(vectors, axis=1, keepdims=True), 1e-8)).astype("<f4")


def search(db, query, limit):
    if not ROOT.is_dir() or sensitive(query) or not _LOCK.acquire(blocking=False):
        return []
    try:
        db.execute("CREATE TABLE IF NOT EXISTS minilm_v1 (id INTEGER PRIMARY KEY, embedding BLOB NOT NULL)")
        # Index a bounded batch per search. Hold no SQLite write lock during inference.
        rows = db.execute(
            "SELECT id, request, reply FROM conversation_turns WHERE request<>'' "
            "AND id NOT IN (SELECT id FROM minilm_v1) ORDER BY id DESC LIMIT 12"
        ).fetchall()
        eligible = [(i, a[:500] + " " + b[:220]) for i, a, b in rows if not sensitive(a) and not sensitive(b)]
        if not rows and not query:
            return False
        vectors = embed([query[:500], *(text for _, text in eligible)])
        if rows:
            encoded = {i: v.tobytes() for (i, _), v in zip(eligible, vectors[1:])}
            with db:
                db.executemany(
                    "INSERT OR IGNORE INTO minilm_v1 VALUES (?,?)",
                    [(i, encoded.get(i, b"")) for i, _, _ in rows],
                )
                db.execute("DELETE FROM minilm_v1 WHERE id NOT IN (SELECT id FROM conversation_turns)")
        if not query:
            return True
        scores = []
        for i, data in db.execute("SELECT id, embedding FROM minilm_v1 WHERE length(embedding)=1536"):
            score = float(vectors[0] @ np.frombuffer(data, dtype="<f4"))
            if score >= 0.47:
                scores.append((score, i))
        results = []
        for _, i in sorted(scores, reverse=True)[:limit]:
            row = db.execute(
                "SELECT happened,request,reply FROM conversation_turns WHERE id=?", (i,)
            ).fetchone()
            if row and not sensitive(row[1]) and not sensitive(row[2]):
                results.append(row)
        return results
    finally:
        _LOCK.release()


def backfill(stop):
    """Only index on a PC where the optional model has been installed."""
    from contextlib import closing

    from core.conversation_recall import _connect

    if not ROOT.is_dir():
        return
    try:
        while not stop.wait(20):
            with closing(_connect()) as db:
                if not search(db, "", 0):
                    break
    except Exception as exc:  # noqa: BLE001 - optional native inference failure
        print(f"[Recall] Index paused ({type(exc).__name__})")


if __name__ == "__main__":
    install()
