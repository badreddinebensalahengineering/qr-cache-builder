import re

PHRASE_VARIANTS = {
    "how are you": [
        "How's it going?",
        "How are you doing?",
        "How have you been?",
        "What's up?",
    ],
    "thank you": [
        "Thanks a lot!",
        "Thanks so much!",
        "I appreciate it!",
    ],
    "goodbye": [
        "See you later!",
        "Bye!",
        "Take care!",
    ],
    "what is your name": [
        "What's your name?",
        "Who am I speaking with?",
        "May I know your name?",
    ],
    "what are your hours": [
        "What time are you open?",
        "When are you open?",
        "What are your opening hours?",
    ],
    "how much does it cost": [
        "What's the price?",
        "How much is it?",
        "What does it cost?",
    ],
    "can you help me": [
        "Could you help me?",
        "Can you assist me?",
        "Would you be able to help?",
    ],
}

SYNONYMS = {
    "good": ["great", "nice", "fine"],
    "bad": ["poor", "not great"],
    "big": ["large", "huge"],
    "small": ["little", "tiny"],
    "fast": ["quick", "rapid"],
    "slow": ["sluggish", "unhurried"],
    "help": ["assist", "aid"],
    "buy": ["purchase", "get"],
    "cost": ["price", "cost"],
    "price": ["cost", "price"],
    "open": ["available", "operating"],
    "close": ["shut", "end"],
    "start": ["begin", "kick off"],
    "stop": ["halt", "end"],
    "easy": ["simple", "straightforward"],
    "hard": ["difficult", "tough"],
    "happy": ["glad", "pleased"],
    "sad": ["unhappy", "down"],
    "important": ["crucial", "essential"],
    "problem": ["issue", "trouble"],
    "question": ["query", "question"],
    "answer": ["reply", "response"],
    "want": ["would like", "wish"],
    "need": ["require", "need"],
    "use": ["utilize", "make use of"],
    "make": ["create", "produce"],
    "show": ["display", "reveal"],
    "find": ["locate", "discover"],
    "get": ["obtain", "receive"],
    "give": ["provide", "offer"],
    "tell": ["let me know", "inform"],
}

CONTRACTIONS = [
    (r"\bdo not\b", "don't"), (r"\bdon't\b", "do not"),
    (r"\bcan not\b", "can't"), (r"\bcan't\b", "cannot"),
    (r"\bwhat is\b", "what's"), (r"\bwhat's\b", "what is"),
    (r"\bhow is\b", "how's"), (r"\bhow's\b", "how is"),
    (r"\bare you\b", "are you"),
    (r"\bi am\b", "I'm"), (r"\bi'm\b", "I am"),
    (r"\byou are\b", "you're"), (r"\byou're\b", "you are"),
]


def _normalize(text):
    return re.sub(r"[^\w\s]", "", text.strip().lower())


def _apply_first_contraction(text):
    for pattern, replacement in CONTRACTIONS:
        new_text, n = re.subn(pattern, replacement, text, count=1, flags=re.IGNORECASE)
        if n:
            return new_text
    return None


def _synonym_variants(text, max_variants=3):
    words = text.split(" ")
    variants = []
    for i, word in enumerate(words):
        clean = re.sub(r"[^\w']", "", word.lower())
        if clean in SYNONYMS:
            for synonym in SYNONYMS[clean]:
                if synonym == clean:
                    continue
                new_words = words.copy()
                suffix = word[len(clean):] if word.lower().endswith(word[len(clean):]) else ""
                new_words[i] = synonym + (word[len(clean):] if not word[:len(clean)].islower() else "")
                candidate = " ".join(new_words)
                candidate = candidate[0].upper() + candidate[1:] if candidate else candidate
                if candidate.lower() != text.lower():
                    variants.append(candidate)
            if len(variants) >= max_variants:
                break
    return variants[:max_variants]


def generate(question, max_variants=3):
    if not question or not question.strip():
        return []

    normalized = _normalize(question)

    for phrase, variants in PHRASE_VARIANTS.items():
        if normalized == phrase or normalized.startswith(phrase):
            return variants[:max_variants]

    results = []

    contraction_variant = _apply_first_contraction(question)
    if contraction_variant and contraction_variant.lower() != question.lower():
        results.append(contraction_variant)

    results.extend(_synonym_variants(question, max_variants=max_variants))

    seen = {question.lower()}
    deduped = []
    for r in results:
        if r.lower() not in seen:
            seen.add(r.lower())
            deduped.append(r)

    return deduped[:max_variants]
