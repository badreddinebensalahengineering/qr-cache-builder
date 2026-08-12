import re

_BULLET_PREFIX = re.compile(r"^[\s\-–—•*]+")
_TRAILING_PUNCT = re.compile(r"[\s?!.,;:]+$")
_WHITESPACE = re.compile(r"\s+")
_APOSTROPHES = re.compile(r"[’‘`]")


def normalize_for_dedup(text):
    if not text:
        return ""
    t = text.strip()
    t = _BULLET_PREFIX.sub("", t)
    t = _TRAILING_PUNCT.sub("", t)
    t = _APOSTROPHES.sub("'", t)
    t = _WHITESPACE.sub(" ", t)
    return t.strip().lower()


def dedupe_keep_order(candidates, exclude_normalized=None):
    seen = set(exclude_normalized or [])
    result = []
    for c in candidates:
        norm = normalize_for_dedup(c)
        if not norm or norm in seen:
            continue
        seen.add(norm)
        result.append(c)
    return result
