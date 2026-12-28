"""Local XLM-R tokenizer and masked mean pooling for multilingual E5."""

import hashlib
import threading
import time
from pathlib import Path

import numpy as np
from django.conf import settings

from scripts.fetch_model import FILES, REVISION, verified

from .text import PROFILE

FINGERPRINT = hashlib.sha256(
    f"{PROFILE}:{REVISION}:{list(FILES.values())}:xlmr:384:mean:l2:cosine:query:passage:512:v1".encode()
).hexdigest()
_lock = threading.Lock()
_instance = None
_retry_after = 0.0


class Offline(Exception):
    """Missing, incompatible or unavailable local model."""


class Encoder:
    def __init__(self):
        paths = [settings.SEARCH_MODEL_DIR / Path(name).name for name in FILES]
        for path, digest in zip(paths, FILES.values(), strict=True):
            if not verified(path, digest):
                raise Offline
        import onnxruntime as ort
        import sentencepiece as sp

        self.tokenizer = sp.SentencePieceProcessor(model_file=str(paths[0]))
        config = ort.SessionOptions()
        config.intra_op_num_threads = 2
        config.inter_op_num_threads = 1
        config.enable_cpu_mem_arena = False
        self.model = ort.InferenceSession(str(paths[1]), config, providers=["CPUExecutionProvider"])
        self.gate = threading.BoundedSemaphore(1)

    def tokens(self, text, kind):
        # XLM-R reserves <s>=0, <pad>=1, </s>=2, <unk>=3.
        ids = self.tokenizer.encode(f"{kind}: {text}")
        return [0] + [i + 1 if i else 3 for i in ids] + [2]

    def batch(self, rows):
        width = max(map(len, rows))
        inputs = np.ones((len(rows), width), dtype=np.int64)
        for i, row in enumerate(rows):
            inputs[i, : len(row)] = row
        mask = (inputs != 1).astype(np.int64)
        states = self.model.run(
            ["last_hidden_state"],
            {"input_ids": inputs, "attention_mask": mask, "token_type_ids": np.zeros_like(inputs)},
        )[0]
        return (states * mask[:, :, None]).sum(axis=1) / mask.sum(axis=1, keepdims=True)

    def encode(self, texts, kind):
        rows = [self.tokens(text, kind) for text in texts]
        if any(len(row) > 512 for row in rows):
            # Preserve the tail of unusually dense technical fragments.
            vectors = []
            for row in rows:
                if len(row) <= 512:
                    vectors.append(self.batch([row])[0])
                    continue
                prefix = self.tokens("", kind)[:-1]
                size = 511 - len(prefix)
                pieces = row[len(prefix) : -1]
                parts = [prefix + pieces[i : i + size] + [2] for i in range(0, len(pieces), size)]
                vectors.append(np.mean([self.batch([part])[0] for part in parts], axis=0))
            result = np.stack(vectors)
        else:
            result = self.batch(rows)
        norms = np.linalg.norm(result, axis=1, keepdims=True)
        if result.shape != (len(rows), 384) or not np.isfinite(result).all() or (norms == 0).any():
            raise Offline
        return (result / norms).astype(np.float32)


def embed(texts, kind):
    global _instance, _retry_after
    if time.monotonic() < _retry_after:
        raise Offline
    try:
        with _lock:
            if time.monotonic() < _retry_after:
                raise Offline
            if _instance is None:
                _instance = Encoder()
        if not _instance.gate.acquire(timeout=3):
            raise Offline
        try:
            return _instance.encode(texts, kind)
        finally:
            _instance.gate.release()
    except Offline:
        if _instance is None and time.monotonic() >= _retry_after:
            _retry_after = time.monotonic() + 30
        raise
    except Exception as exc:
        # Keep document contents and provider exceptions out of the web and worker logs.
        _retry_after = time.monotonic() + 30
        raise Offline from exc
