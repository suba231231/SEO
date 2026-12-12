import hashlib
import math
import re
from functools import lru_cache

EMBEDDING_DIM = 384
_TOKEN_RE = re.compile(r"[a-z0-9]+")


@lru_cache(maxsize=1)
def _load_sentence_transformer():
    try:
        from sentence_transformers import SentenceTransformer

        return SentenceTransformer("all-MiniLM-L6-v2")
    except Exception:
        return None


def _hash_feature(feature: str, dim: int = EMBEDDING_DIM) -> tuple[int, float]:
    digest = hashlib.blake2b(feature.encode("utf-8"), digest_size=8).digest()
    val = int.from_bytes(digest, "little")
    idx = val % dim
    sign = 1.0 if ((val >> 8) & 1) == 0 else -1.0
    return idx, sign


def _deterministic_embed(text: str, dim: int = EMBEDDING_DIM) -> list[float]:
    vec = [0.0] * dim
    tokens = _TOKEN_RE.findall(text.lower())
    if not tokens:
        return vec

    for tok in tokens:
        idx, sign = _hash_feature(f"w:{tok}", dim)
        vec[idx] += sign * 2.0
        if len(tok) >= 3:
            for i in range(len(tok) - 2):
                c_idx, c_sign = _hash_feature(f"c:{tok[i:i+3]}", dim)
                vec[c_idx] += c_sign * 0.6

    for i in range(len(tokens) - 1):
        b_idx, b_sign = _hash_feature(f"b:{tokens[i]}_{tokens[i+1]}", dim)
        vec[b_idx] += b_sign * 1.5

    norm = math.sqrt(sum(v * v for v in vec))
    if norm > 0:
        vec = [round(v / norm, 6) for v in vec]
    return vec


def embed_texts(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []
    model = _load_sentence_transformer()
    if model is not None:
        try:
            vectors = model.encode(texts, normalize_embeddings=True)
            return [[round(float(x), 6) for x in row] for row in vectors]
        except Exception:
            pass
    return [_deterministic_embed(t) for t in texts]


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return max(-1.0, min(1.0, dot / (na * nb)))
