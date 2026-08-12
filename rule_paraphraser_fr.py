import re

PHRASE_VARIANTS = {
    "comment allez vous": [
        "Comment ça va ?",
        "Ça va ?",
        "Comment tu vas ?",
        "Comment te sens-tu ?",
    ],
    "merci": [
        "Merci beaucoup !",
        "Je vous remercie !",
        "Merci infiniment !",
    ],
    "au revoir": [
        "À bientôt !",
        "À plus tard !",
        "Prenez soin de vous !",
    ],
    "quel est votre nom": [
        "Comment vous appelez-vous ?",
        "C'est quoi votre nom ?",
        "Qui êtes-vous ?",
    ],
    "quels sont vos horaires": [
        "À quelle heure êtes-vous ouverts ?",
        "Quand êtes-vous ouverts ?",
        "Quelles sont vos heures d'ouverture ?",
    ],
    "combien ça coûte": [
        "Quel est le prix ?",
        "C'est combien ?",
        "Quel est le tarif ?",
    ],
    "pouvez vous m aider": [
        "Pourriez-vous m'aider ?",
        "Pouvez-vous m'assister ?",
        "Est-ce que vous pouvez m'aider ?",
        "J'ai besoin d'aide, vous pouvez ?",
    ],
    "aidez vous a la visa": [
        "Est-ce que vous accompagnez pour le visa ?",
        "Proposez-vous une aide pour le visa ?",
        "Pouvez-vous m'aider pour ma demande de visa ?",
    ],
}

SYNONYMS = {
    "bon": ["bien", "excellent", "super"],
    "mauvais": ["médiocre", "pas terrible"],
    "grand": ["large", "important", "vaste"],
    "petit": ["minuscule", "réduit"],
    "rapide": ["vite fait", "prompt"],
    "lent": ["lambin"],
    "aider": ["assister", "accompagner", "soutenir"],
    "acheter": ["se procurer"],
    "coût": ["prix", "tarif"],
    "prix": ["coût", "tarif"],
    "ouvert": ["disponible", "accessible"],
    "fermer": ["clôturer", "terminer"],
    "commencer": ["débuter", "démarrer"],
    "arrêter": ["stopper", "cesser"],
    "facile": ["simple"],
    "difficile": ["compliqué", "ardu"],
    "content": ["heureux", "satisfait"],
    "triste": ["malheureux"],
    "important": ["essentiel", "crucial"],
    "problème": ["souci", "difficulté"],
    "question": ["interrogation"],
    "réponse": ["réplique"],
    "vouloir": ["souhaiter", "désirer"],
    "besoin": ["nécessité"],
    "utiliser": ["se servir de", "employer"],
    "faire": ["réaliser", "effectuer"],
    "montrer": ["afficher", "présenter"],
    "trouver": ["localiser", "découvrir"],
    "obtenir": ["recevoir"],
    "donner": ["fournir", "offrir"],
    "dire": ["indiquer", "informer"],
}

CONTRACTIONS = [
    (r"\bqu'est-ce que\b", "qu'est ce que"),
    (r"\bpouvez-vous\b", "pouvez vous"),
    (r"\bpourriez-vous\b", "pourriez vous"),
    (r"\best-ce que\b", "est ce que"),
]


def _normalize(text):
    return re.sub(r"[^\w\s]", "", text.strip().lower())


def _synonym_variants(text, max_variants=4):
    words = text.split(" ")
    variants = []
    for i, word in enumerate(words):
        clean = re.sub(r"[^\wàâäéèêëïîôöùûüç']", "", word.lower())
        if clean in SYNONYMS:
            for synonym in SYNONYMS[clean]:
                if synonym == clean:
                    continue
                new_words = words.copy()
                new_words[i] = synonym
                candidate = " ".join(new_words)
                candidate = candidate[0].upper() + candidate[1:] if candidate else candidate
                if candidate.lower() != text.lower():
                    variants.append(candidate)
            if len(variants) >= max_variants:
                break
    return variants[:max_variants]


def generate(question, max_variants=6):
    if not question or not question.strip():
        return []

    normalized = _normalize(question)

    for phrase, variants in PHRASE_VARIANTS.items():
        if normalized == phrase or normalized.startswith(phrase):
            return variants[:max_variants]

    results = []
    results.extend(_synonym_variants(question, max_variants=max_variants))

    seen = {question.lower()}
    deduped = []
    for r in results:
        if r.lower() not in seen:
            seen.add(r.lower())
            deduped.append(r)

    return deduped[:max_variants]
