import json
import os
import re
import subprocess

import requests

OLLAMA_MODEL = "qwen3:4b"
GROQ_MODEL = "llama-3.1-8b-instant"
GROQ_BASE_URL = "https://api.groq.com/openai/v1"
LANG_NAMES = {"fr": "French", "en": "English"}

_NUMBERED_LINE = re.compile(r"^\s*\d+[.\)]\s*(.+)$")


def active_provider():
    return "groq" if os.environ.get("GROQ_API_KEY") else "ollama"


def _call_groq(prompt, temperature=0.9):
    api_key = os.environ.get("GROQ_API_KEY")
    try:
        resp = requests.post(
            f"{GROQ_BASE_URL}/chat/completions",
            headers={"Authorization": f"Bearer {api_key}"},
            json={
                "model": GROQ_MODEL,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": temperature,
            },
            timeout=60,
        )
        resp.raise_for_status()
        data = resp.json()
        return data["choices"][0]["message"]["content"]
    except Exception as exc:
        print(f"[llm] appel Groq echoue: {exc}", flush=True)
        return None


def _call_ollama(prompt, temperature=0.9):
    payload = json.dumps({
        "model": OLLAMA_MODEL,
        "prompt": prompt,
        "stream": False,
        "options": {"temperature": temperature},
    })
    try:
        result = subprocess.run(
            ["wsl.exe", "-d", "Ubuntu", "--", "curl", "-s", "--max-time", "280",
             "http://localhost:11434/api/generate", "-d", payload],
            capture_output=True, text=True, timeout=300, encoding="utf-8",
        )
        if result.returncode != 0:
            print(f"[llm] wsl/ollama call failed (code {result.returncode}): {result.stderr[:300]}", flush=True)
            return None
        data = json.loads(result.stdout)
        return data.get("response", "")
    except Exception as exc:
        print(f"[llm] ollama call failed: {exc}", flush=True)
        return None


def _call_llm(prompt, temperature=0.9):
    if active_provider() == "groq":
        return _call_groq(prompt, temperature=temperature)
    return _call_ollama(prompt, temperature=temperature)


def _parse_numbered_list(text):
    """Only accept lines that actually look like '1. ...' numbered items —
    a reasoning model's stray prose (if it leaks past the thinking block)
    won't match and gets silently dropped instead of polluting the results."""
    if not text:
        return []
    lines = []
    for raw_line in text.strip().splitlines():
        m = _NUMBERED_LINE.match(raw_line.strip())
        if not m:
            continue
        line = m.group(1).strip().strip('"').strip()
        if line:
            lines.append(line)
    return lines


def generate_variants(question, output_lang, n=10, temperature=0.9):
    """Ask a real LLM to genuinely rephrase `question`, output in `output_lang`
    ('fr' or 'en'). Used both for same-language reformulation (output_lang ==
    the question's language) and for translation+paraphrase in one shot
    (output_lang == the other language). Provider: Groq if GROQ_API_KEY is set,
    otherwise local Ollama via WSL."""
    lang_name = LANG_NAMES.get(output_lang, output_lang)
    prompt = (
        f"A student wants to ask this question to a study-abroad advisory chatbot: \"{question}\"\n\n"
        f"Generate {n} genuinely different ways a real student might type this same question "
        f"in {lang_name} in a chat box — different vocabulary and sentence structure, some more "
        f"formal, some casual, some with a bit of extra context.\n\n"
        f"Rules:\n"
        f"- Change wording and structure meaningfully, not just a single word swap or reordering.\n"
        f"- BUT every version must stay UNAMBIGUOUSLY about the exact same specific topic — a person "
        f"reading it, with no other context, must immediately understand it's asking the same thing "
        f"and be able to give the exact same answer. If a rephrasing could plausibly be asking about "
        f"something else instead, it is WRONG — do not include it.\n"
        f"- Do not drop the core topic itself; you can use a related word or a short descriptive phrase "
        f"instead of repeating the exact same term, but never remove the topic entirely.\n"
        f"- Avoid one-word or ultra-short fragments that lose the meaning on their own.\n\n"
        f"Output ONLY a numbered list, one question per line, no explanations, no extra text.\n\n"
        f"Original question: {question}"
    )
    text = _call_llm(prompt, temperature=temperature)
    return _parse_numbered_list(text)
