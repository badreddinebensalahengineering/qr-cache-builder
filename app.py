import json
import os
import threading
from pathlib import Path

os.environ.setdefault("USE_TF", "0")
os.environ.setdefault("TRANSFORMERS_NO_TF", "1")

from flask import Flask, jsonify, request, render_template
from sentence_transformers import SentenceTransformer, util

import llm_paraphraser
import rule_paraphraser
import rule_paraphraser_fr
import translator
from text_utils import dedupe_keep_order, normalize_for_dedup

DATA_FILE = Path(__file__).parent / "qa_data.json"
# Calibre sur le vrai cache semantique inodev (rag-pipeline/config/settings.py) :
# meme modele d'embedding, meme seuil. Vraies reformulations ~0.69-0.93,
# questions differentes ~0.35-0.40 (calibration empirique inodev).
SIMILARITY_THRESHOLD = 0.85
NEAR_DUPLICATE_THRESHOLD = SIMILARITY_THRESHOLD
DRIFT_WARNING_THRESHOLD = 0.45

app = Flask(__name__)

_embedder = SentenceTransformer("sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2")

_ai_paraphraser_lock = threading.Lock()
_ai_paraphraser = None
_ai_paraphraser_loading = False


def get_ai_paraphraser_if_ready():
    with _ai_paraphraser_lock:
        return _ai_paraphraser


def _load_ai_paraphraser_in_background():
    global _ai_paraphraser, _ai_paraphraser_loading
    with _ai_paraphraser_lock:
        if _ai_paraphraser is not None or _ai_paraphraser_loading:
            return
        _ai_paraphraser_loading = True

    try:
        from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

        tokenizer = AutoTokenizer.from_pretrained("ramsrigouthamg/t5_paraphraser")
        model = AutoModelForSeq2SeqLM.from_pretrained("ramsrigouthamg/t5_paraphraser", low_cpu_mem_usage=False)
        with _ai_paraphraser_lock:
            _ai_paraphraser = (tokenizer, model)
        print("[paraphraser] modele IA (EN) charge et pret.", flush=True)
    except Exception as exc:
        print(f"[paraphraser] echec du chargement en arriere-plan: {exc}", flush=True)
    finally:
        with _ai_paraphraser_lock:
            _ai_paraphraser_loading = False


threading.Thread(target=_load_ai_paraphraser_in_background, daemon=True).start()
translator.load_all_in_background()


def load_data():
    if not DATA_FILE.exists():
        return {"groups": []}
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_data(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def english_reformulations(question, max_ai=16, max_rules=8):
    results = []

    paraphraser = get_ai_paraphraser_if_ready()
    if paraphraser is not None:
        try:
            tokenizer, model = paraphraser
            prompt = f"paraphrase: {question} </s>"
            input_ids = tokenizer.encode(prompt, return_tensors="pt")
            num_groups = min(max_ai, 8)
            num_beams = max(max_ai, num_groups)
            if num_beams % num_groups != 0:
                num_beams += num_groups - (num_beams % num_groups)
            outputs = model.generate(
                input_ids,
                max_length=64,
                num_beams=num_beams,
                num_beam_groups=num_groups,
                diversity_penalty=1.5,
                num_return_sequences=max_ai,
                do_sample=False,
            )
            for out in outputs:
                text = tokenizer.decode(out, skip_special_tokens=True).strip()
                if text:
                    results.append(text)
        except Exception as exc:
            print(f"[paraphrase] AI generation failed: {exc}")

    results.extend(rule_paraphraser.generate(question, max_variants=max_rules))

    return dedupe_keep_order(results, exclude_normalized={normalize_for_dedup(question)})


def french_reformulations(question, max_rules=8):
    results = list(rule_paraphraser_fr.generate(question, max_variants=max_rules))
    return dedupe_keep_order(results, exclude_normalized={normalize_for_dedup(question)})


def _find_collisions(candidates, data, exclude_group_index=None):
    other_questions = []
    for gi, group in enumerate(data["groups"]):
        if gi == exclude_group_index:
            continue
        for glang, qs in group.get("questions", {}).items():
            for q in qs:
                other_questions.append((gi, glang, q))

    collisions = [None] * len(candidates)
    if not other_questions:
        return collisions

    other_texts = [q for _, _, q in other_questions]
    cand_emb = _embedder.encode(candidates, convert_to_tensor=True)
    other_emb = _embedder.encode(other_texts, convert_to_tensor=True)
    scores = util.cos_sim(cand_emb, other_emb)

    for i, row in enumerate(scores):
        best_score = -1.0
        best_match = None
        for (gi, glang, q), score in zip(other_questions, row):
            score = float(score)
            if score > best_score:
                best_score = score
                best_match = (gi, glang, q)
        if best_score >= SIMILARITY_THRESHOLD and best_match:
            gi, glang, q = best_match
            collisions[i] = {
                "group_index": gi,
                "matched_question": q,
                "matched_lang": glang,
                "answers": data["groups"][gi].get("answers", {}),
                "score": round(best_score, 3),
            }
    return collisions


def build_suggestion_list(candidates, original_question, data, exclude_group_index=None, max_results=25):
    """Rank candidate reformulations by how much value they'd add to the real
    semantic cache: a variant the cache would already match (>= SIMILARITY_THRESHOLD
    against the original) is redundant to store; one scoring well below the
    threshold is a phrasing real users might type that the cache would currently
    MISS, which is exactly what's worth pre-adding to the group."""
    if not candidates:
        return []

    collisions = _find_collisions(candidates, data, exclude_group_index)

    orig_emb = _embedder.encode(original_question, convert_to_tensor=True)
    cand_emb = _embedder.encode(candidates, convert_to_tensor=True)
    self_scores = util.cos_sim(orig_emb, cand_emb)[0]

    items = []
    for text, score, collision in zip(candidates, self_scores, collisions):
        score = float(score)
        if score >= NEAR_DUPLICATE_THRESHOLD:
            novelty = "duplicate"
        elif score < DRIFT_WARNING_THRESHOLD:
            novelty = "check_meaning"
        else:
            novelty = "valuable"
        items.append({
            "text": text,
            "novelty_score": round(score, 3),
            "novelty": novelty,
            "collision": collision,
        })

    items.sort(key=lambda x: x["novelty_score"])
    return items[:max_results]


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/groups", methods=["GET"])
def get_groups():
    return jsonify(load_data())


@app.route("/api/translate-text", methods=["POST"])
def translate_text():
    payload = request.get_json(force=True)
    text = (payload.get("text") or "").strip()
    src_lang = payload.get("src_lang")
    tgt_lang = payload.get("tgt_lang")

    if not text or src_lang not in translator.SUPPORTED_LANGS or tgt_lang not in translator.SUPPORTED_LANGS:
        return jsonify({"translated": None, "ready": False})

    if not translator.is_ready(src_lang, tgt_lang):
        return jsonify({"translated": None, "ready": False})

    result = translator.translate(text, src_lang, tgt_lang, num_return_sequences=1)
    return jsonify({"translated": result[0] if result else None, "ready": True})


@app.route("/api/suggest", methods=["POST"])
def suggest():
    payload = request.get_json(force=True)
    question = (payload.get("question") or "").strip()
    include_reformulations = payload.get("reformulate", False)
    exclude_group_index = payload.get("exclude_group_index")

    if not question:
        return jsonify({"similar": [], "source_lang": None})

    src_lang = translator.detect_language(question)
    tgt_lang = translator.other_language(src_lang)

    data = load_data()

    all_questions = []
    for gi, group in enumerate(data["groups"]):
        for lang, qs in group.get("questions", {}).items():
            for q in qs:
                all_questions.append((gi, lang, q))

    similar = []
    if all_questions:
        texts = [q for _, _, q in all_questions]
        q_emb = _embedder.encode(question, convert_to_tensor=True)
        corpus_emb = _embedder.encode(texts, convert_to_tensor=True)
        scores = util.cos_sim(q_emb, corpus_emb)[0]

        seen_groups = {}
        for (gi, lang, q), score in zip(all_questions, scores):
            score = float(score)
            if score < SIMILARITY_THRESHOLD:
                continue
            if gi not in seen_groups or score > seen_groups[gi]["score"]:
                seen_groups[gi] = {
                    "group_index": gi,
                    "matched_question": q,
                    "matched_lang": lang,
                    "answers": data["groups"][gi].get("answers", {}),
                    "score": round(score, 3),
                }
        similar = sorted(seen_groups.values(), key=lambda x: -x["score"])[:5]

    result = {
        "similar": similar,
        "source_lang": src_lang,
        "target_lang": tgt_lang,
        "same_lang_variants": [],
        "target_lang_variants": [],
        "translation_ready": translator.is_ready(src_lang, tgt_lang),
    }

    if include_reformulations:
        # Source principale : un vrai LLM (qwen3:4b via Ollama/WSL), seul capable
        # de reformuler avec un vocabulaire/structure genuinement differents plutot
        # que de rester ancre pres du texte original (ce que font T5/MarianMT).
        same_lang_variants = llm_paraphraser.generate_variants(question, src_lang, n=12)
        target_variants = llm_paraphraser.generate_variants(question, tgt_lang, n=12)

        # Repli si Ollama/WSL est indisponible : anciennes methodes (modeles dedies).
        if not same_lang_variants:
            print("[suggest] LLM indisponible, repli sur T5/regles pour same_lang", flush=True)
            if src_lang == "en":
                same_lang_variants = english_reformulations(question)
            else:
                same_lang_variants = french_reformulations(question)

        if not target_variants:
            print("[suggest] LLM indisponible, repli sur MarianMT pour target_lang", flush=True)
            target_variants = dedupe_keep_order(
                translator.translate(question, src_lang, tgt_lang, num_return_sequences=16, diverse=True)
            )

        same_lang_variants = dedupe_keep_order(
            same_lang_variants, exclude_normalized={normalize_for_dedup(question)}
        )
        target_variants = dedupe_keep_order(target_variants)

        result["same_lang_variants"] = build_suggestion_list(
            same_lang_variants, question, data, exclude_group_index
        )
        result["target_lang_variants"] = build_suggestion_list(
            target_variants, question, data, exclude_group_index
        )

    return jsonify(result)


@app.route("/api/save", methods=["POST"])
def save():
    payload = request.get_json(force=True)
    answers = payload.get("answers") or {}
    questions = payload.get("questions") or {}
    group_index = payload.get("group_index")
    edit_mode = bool(payload.get("edit_mode"))

    answers = {lang: a.strip() for lang, a in answers.items() if a and a.strip()}
    questions = {
        lang: [q.strip() for q in qs if q.strip()]
        for lang, qs in questions.items()
        if any(q.strip() for q in qs)
    }

    if not questions:
        return jsonify({"error": "Aucune question fournie."}), 400

    if len(answers) == 1:
        (known_lang, known_text), = answers.items()
        for other_lang in translator.SUPPORTED_LANGS:
            if other_lang == known_lang or other_lang in answers:
                continue
            if translator.is_ready(known_lang, other_lang):
                translated = translator.translate(known_text, known_lang, other_lang, num_return_sequences=1)
                if translated:
                    answers[other_lang] = translated[0]

    data = load_data()

    if group_index is not None and 0 <= group_index < len(data["groups"]):
        existing = data["groups"][group_index]

        if edit_mode:
            # Edition complete : le formulaire envoie l'etat final voulu du
            # groupe (questions retirees par l'utilisateur ne reviennent pas).
            for lang in questions:
                if lang not in answers:
                    return jsonify({
                        "error": f"Une reponse en '{lang}' est requise pour ce groupe."
                    }), 400
            existing["answers"] = answers
            existing["questions"] = questions
        else:
            # Fusion ('Regrouper ici') : on ajoute seulement, jamais de suppression.
            existing.setdefault("answers", {})
            existing.setdefault("questions", {})
            for lang, qs in questions.items():
                existing["questions"].setdefault(lang, [])
                for q in qs:
                    if q not in existing["questions"][lang]:
                        existing["questions"][lang].append(q)
            for lang, a in answers.items():
                existing["answers"][lang] = a
            for lang in existing["questions"]:
                if lang not in existing["answers"]:
                    return jsonify({
                        "error": f"Une reponse en '{lang}' est requise pour ce groupe."
                    }), 400
    else:
        for lang in questions:
            if lang not in answers:
                return jsonify({
                    "error": f"Une reponse en '{lang}' est requise pour un nouveau groupe."
                }), 400
        data["groups"].append({"answers": answers, "questions": questions})

    save_data(data)
    return jsonify(data)


@app.route("/api/group/<int:group_index>", methods=["DELETE"])
def delete_group(group_index):
    data = load_data()
    if 0 <= group_index < len(data["groups"]):
        data["groups"].pop(group_index)
        save_data(data)
        return jsonify(data)
    return jsonify({"error": "Groupe introuvable."}), 404


if __name__ == "__main__":
    app.run(debug=True, port=5000, use_reloader=False)
