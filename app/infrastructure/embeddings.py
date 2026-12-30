"""Embeddings leves determinísticos (sem API externa no modo simulado)."""

from __future__ import annotations

import hashlib
import math
import re

import numpy as np

DIM = 64


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]{3,}", text.lower())


def embed_text(text: str) -> list[float]:
    vec = np.zeros(DIM, dtype=np.float32)
    tokens = _tokenize(text)
    if not tokens:
        return vec.tolist()
    for tok in tokens:
        h = hashlib.sha256(tok.encode()).digest()
        for i in range(DIM):
            vec[i] += ((h[i % len(h)] / 255.0) - 0.5) * 2
    norm = math.sqrt(float(np.dot(vec, vec))) or 1.0
    vec = vec / norm
    return vec.tolist()