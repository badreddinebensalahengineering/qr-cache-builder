import threading

from langdetect import DetectorFactory, detect

DetectorFactory.seed = 0

SUPPORTED_LANGS = ("fr", "en")
MODEL_NAMES = {
    ("en", "fr"): "Helsinki-NLP/opus-mt-en-fr",
    ("fr", "en"): "Helsinki-NLP/opus-mt-fr-en",
}

_lock = threading.Lock()
_models = {}
_loading = set()


def detect_language(text):
    try:
        lang = detect(text.lower())
    except Exception:
        return "en"
    return "fr" if lang == "fr" else "en"


def other_language(lang):
    return "en" if lang == "fr" else "fr"


def is_ready(src, tgt):
    with _lock:
        return (src, tgt) in _models


def any_ready():
    with _lock:
        return len(_models) > 0


def load_pair_in_background(src, tgt):
    key = (src, tgt)
    with _lock:
        if key in _models or key in _loading:
            return
        _loading.add(key)

    def _worker():
        import os

        os.environ.setdefault("HF_HUB_DOWNLOAD_TIMEOUT", "20")

        from transformers import MarianMTModel, MarianTokenizer

        name = MODEL_NAMES[key]
        max_attempts = 5
        for attempt in range(1, max_attempts + 1):
            try:
                print(f"[translator] {src}->{tgt} tentative {attempt}/{max_attempts}...", flush=True)
                tokenizer = MarianTokenizer.from_pretrained(name)
                model = MarianMTModel.from_pretrained(name, low_cpu_mem_usage=False)
                with _lock:
                    _models[key] = (tokenizer, model)
                print(f"[translator] {src}->{tgt} pret.", flush=True)
                break
            except Exception as exc:
                print(f"[translator] echec tentative {attempt} pour {src}->{tgt}: {exc}", flush=True)
        else:
            print(f"[translator] abandon apres {max_attempts} tentatives pour {src}->{tgt}.", flush=True)

        with _lock:
            _loading.discard(key)

    threading.Thread(target=_worker, daemon=True).start()


def load_all_in_background():
    load_pair_in_background("en", "fr")
    load_pair_in_background("fr", "en")


def translate(text, src, tgt, num_return_sequences=1, do_sample=False, diverse=False):
    key = (src, tgt)
    with _lock:
        pair = _models.get(key)
    if pair is None:
        return []

    tokenizer, model = pair
    batch = tokenizer([text], return_tensors="pt", padding=True)
    gen_kwargs = dict(
        max_length=64,
        num_return_sequences=num_return_sequences,
    )
    if diverse:
        num_groups = min(num_return_sequences, 4)
        num_beams = max(num_return_sequences, num_groups)
        if num_beams % num_groups != 0:
            num_beams += num_groups - (num_beams % num_groups)
        gen_kwargs.update(
            num_beams=num_beams,
            num_beam_groups=num_groups,
            diversity_penalty=1.2,
            do_sample=False,
        )
    elif do_sample:
        gen_kwargs.update(do_sample=True, top_k=50, top_p=0.95, num_beams=1)
    else:
        gen_kwargs.update(num_beams=max(4, num_return_sequences))

    outputs = model.generate(**batch, **gen_kwargs)
    results = [tokenizer.decode(o, skip_special_tokens=True).strip() for o in outputs]

    seen = set()
    deduped = []
    for r in results:
        if r and r.lower() not in seen:
            seen.add(r.lower())
            deduped.append(r)
    return deduped
