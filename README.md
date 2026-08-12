# Constructeur de Questions/Réponses bilingue (FR/EN)

Outil web local pour enrichir manuellement un cache sémantique de chatbot : à partir d'une question, il propose des reformulations réalistes (générées par LLM) dans les deux langues, détecte les collisions avec d'autres groupes existants, et enregistre le tout dans `qa_data.json`.

## Démarrage rapide

```powershell
git clone <URL_DU_DEPOT>
cd QR
powershell -ExecutionPolicy Bypass -File run.ps1
```

Le script `run.ps1` s'occupe de tout automatiquement :
1. Vérifie que Python est installé (sinon vous guide pour l'installer).
2. Crée un environnement virtuel et installe les dépendances.
3. Demande votre clé Groq (gratuite sur [console.groq.com](https://console.groq.com)) — nécessaire pour la génération des reformulations.
4. Lance le serveur et ouvre `http://127.0.0.1:5000`.

> Si PowerShell refuse d'exécuter le script (politique de sécurité par défaut), utilisez la commande avec `-ExecutionPolicy Bypass` comme ci-dessus, ou autorisez une fois avec `Set-ExecutionPolicy RemoteSigned -Scope CurrentUser`.

## Premier lancement

Le tout premier démarrage télécharge automatiquement les modèles d'embeddings et de traduction (~1 Go, indépendants de Groq) — comptez 15–20 minutes selon la connexion. Les lancements suivants sont quasi instantanés.

## Fonctionnement

1. Tapez une question (français ou anglais, détection automatique).
2. L'outil recherche si elle ressemble à un groupe déjà enregistré.
3. Génère ~12 reformulations dans la même langue + ~12 dans l'autre langue (via LLM Groq).
4. Chaque suggestion est notée :
   - 🎯 **valuable** — le cache sémantique actuel raterait cette formulation, donc utile à ajouter.
   - 🔁 **duplicate** — le cache la détecterait déjà, redondant.
   - ❓ **check_meaning** — score très bas, vérifier que le sens n'a pas dérivé.
5. Sélectionnez les bonnes variantes, donnez la réponse dans une langue (l'autre est traduite automatiquement), et enregistrez.

## Format des données

```json
{
  "groups": [
    {
      "answers": { "fr": "Réponse en français", "en": "Answer in English" },
      "questions": {
        "fr": ["Question reformulée 1", "..."],
        "en": ["Rephrased question 1", "..."]
      }
    }
  ]
}
```

## Sans clé Groq

L'outil se rabat automatiquement sur Ollama en local (nécessite une installation séparée d'Ollama + du modèle `qwen3:4b`) — non recommandé pour un usage partagé, préférez Groq.
