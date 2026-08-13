const questionInput = document.getElementById("question-input");
const langDetected = document.getElementById("lang-detected");
const suggestionsBox = document.getElementById("suggestions");
const similarList = document.getElementById("similar-list");
const sameLangList = document.getElementById("same-lang-list");
const targetLangList = document.getElementById("target-lang-list");
const sameLangTitle = document.getElementById("same-lang-title");
const targetLangTitle = document.getElementById("target-lang-title");
const genBtn = document.getElementById("gen-btn");
const translationStatus = document.getElementById("translation-status");
const selectedFrEl = document.getElementById("selected-fr");
const selectedEnEl = document.getElementById("selected-en");
const answerFr = document.getElementById("answer-fr");
const answerEn = document.getElementById("answer-en");
const saveBtn = document.getElementById("save-btn");
const resetBtn = document.getElementById("reset-btn");
const statusMsg = document.getElementById("status-msg");
const groupsListEl = document.getElementById("groups-list");
const lockedBanner = document.getElementById("locked-banner");

const LANG_NAMES = { fr: "français", en: "anglais" };

let selected = { fr: [], en: [] };
let selectedGroupIndex = null;
let isEditMode = false;
let debounceTimer = null;
let currentSrcLang = null;
let currentTgtLang = null;

function setStatus(text, isError = false) {
  statusMsg.textContent = text;
  statusMsg.style.color = isError ? "#e0453f" : "#2f6fed";
}

function renderSelected() {
  const render = (el, lang) => {
    el.innerHTML = "";
    selected[lang].forEach((q, idx) => {
      const li = document.createElement("li");
      const span = document.createElement("span");
      span.textContent = q;
      const btn = document.createElement("button");
      btn.textContent = "×";
      btn.className = "small danger";
      btn.onclick = () => {
        selected[lang].splice(idx, 1);
        renderSelected();
      };
      li.append(span, btn);
      el.appendChild(li);
    });
  };
  render(selectedFrEl, "fr");
  render(selectedEnEl, "en");
}

function addSelected(lang, text) {
  const trimmed = text.trim();
  if (!trimmed || selected[lang].includes(trimmed)) return;
  selected[lang].push(trimmed);
  renderSelected();
}

function lockToGroup(groupIndex, answers) {
  selectedGroupIndex = groupIndex;
  isEditMode = false;
  answerFr.value = answers.fr || "";
  answerEn.value = answers.en || "";
  lockedBanner.textContent = `Regroupé avec le groupe existant #${groupIndex} — les réponses ci-dessous viennent de ce groupe.`;
  lockedBanner.classList.remove("hidden");
}

function unlockGroup() {
  selectedGroupIndex = null;
  isEditMode = false;
  lockedBanner.classList.add("hidden");
  lockedBanner.textContent = "";
}

function editGroup(groupIndex, group) {
  selectedGroupIndex = groupIndex;
  isEditMode = true;
  selected = {
    fr: [...(group.questions?.fr || [])],
    en: [...(group.questions?.en || [])],
  };
  renderSelected();
  answerFr.value = group.answers?.fr || "";
  answerEn.value = group.answers?.en || "";
  lockedBanner.textContent = `Édition du groupe #${groupIndex} — retirez/ajoutez des questions puis enregistrez pour appliquer les changements.`;
  lockedBanner.classList.remove("hidden");
  setStatus(`Groupe #${groupIndex} chargé pour édition.`);
  window.scrollTo({ top: 0, behavior: "smooth" });
}

async function fetchSuggestions(question, reformulate) {
  const res = await fetch("/api/suggest", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, reformulate, exclude_group_index: selectedGroupIndex }),
  });
  return res.json();
}

function renderSimilar(similar) {
  similarList.innerHTML = "";
  if (!similar.length) {
    similarList.innerHTML = "<li>Aucune question similaire trouvée.</li>";
    return;
  }
  similar.forEach((item) => {
    const li = document.createElement("li");
    const left = document.createElement("div");
    const answerPreview = item.answers[item.matched_lang] || Object.values(item.answers)[0] || "";
    left.innerHTML = `<span class="lang-tag">${item.matched_lang}</span>${item.matched_question}<span class="answer-preview">→ ${answerPreview}</span>`;
    const right = document.createElement("div");
    const scoreSpan = document.createElement("span");
    scoreSpan.className = "score";
    scoreSpan.textContent = `${Math.round(item.score * 100)}%`;
    const btn = document.createElement("button");
    btn.textContent = "Regrouper ici";
    btn.className = "small";
    btn.onclick = () => {
      lockToGroup(item.group_index, item.answers);
      const lang = currentSrcLang || item.matched_lang;
      addSelected(lang, questionInput.value);
      questionInput.value = "";
      suggestionsBox.classList.add("hidden");
      setStatus(`Question ajoutée au groupe existant #${item.group_index}.`);
    };
    right.append(scoreSpan, btn);
    li.append(left, right);
    similarList.appendChild(li);
  });
}

const NOVELTY_LABELS = {
  valuable: { icon: "🎯", label: "échapperait au cache actuel", cls: "novelty-valuable" },
  check_meaning: { icon: "❓", label: "très éloigné — vérifier le sens", cls: "novelty-check" },
  duplicate: { icon: "🔁", label: "le cache la détecterait déjà", cls: "novelty-duplicate" },
};

function renderVariantList(el, items, lang) {
  el.innerHTML = "";
  if (!items.length) {
    el.innerHTML = "<li>Aucune variante disponible.</li>";
    return;
  }
  items.forEach((item) => {
    const text = item.text;
    const li = document.createElement("li");
    if (item.collision) li.classList.add("collision");
    const left = document.createElement("div");
    let html = text;
    const badge = NOVELTY_LABELS[item.novelty];
    if (badge) {
      const pct = Math.round(item.novelty_score * 100);
      html += `<span class="novelty-badge ${badge.cls}">${badge.icon} ${pct}% — ${badge.label}</span>`;
    }
    if (item.collision) {
      const c = item.collision;
      const ans = c.answers[c.matched_lang] || Object.values(c.answers)[0] || "";
      html += `<span class="collision-warning">⚠ ${Math.round(c.score * 100)}% proche du groupe #${c.group_index} (${c.matched_lang}: "${c.matched_question}" → ${ans})</span>`;
    }
    left.innerHTML = html;
    const btn = document.createElement("button");
    btn.textContent = "Ajouter";
    btn.className = item.collision ? "small danger" : "small";
    btn.onclick = () => {
      addSelected(lang, text);
      setStatus(`Variante (${LANG_NAMES[lang]}) ajoutée.`);
    };
    li.append(left, btn);
    el.appendChild(li);
  });
}

questionInput.addEventListener("input", () => {
  clearTimeout(debounceTimer);
  const value = questionInput.value.trim();
  if (!value) {
    suggestionsBox.classList.add("hidden");
    langDetected.textContent = "";
    return;
  }
  debounceTimer = setTimeout(async () => {
    const data = await fetchSuggestions(value, false);
    currentSrcLang = data.source_lang;
    currentTgtLang = data.target_lang;
    langDetected.textContent = `Langue détectée : ${LANG_NAMES[currentSrcLang] || currentSrcLang}`;
    sameLangTitle.textContent = `Variantes en ${LANG_NAMES[currentSrcLang] || currentSrcLang}`;
    targetLangTitle.textContent = `Traduction + variantes en ${LANG_NAMES[currentTgtLang] || currentTgtLang}`;
    suggestionsBox.classList.remove("hidden");
    renderSimilar(data.similar);
    sameLangList.innerHTML = "";
    targetLangList.innerHTML = "";
  }, 350);
});

questionInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter") {
    e.preventDefault();
    const lang = currentSrcLang || "en";
    addSelected(lang, questionInput.value);
    questionInput.value = "";
    suggestionsBox.classList.add("hidden");
  }
});

genBtn.addEventListener("click", async () => {
  const value = questionInput.value.trim();
  if (!value) {
    setStatus("Tapez d'abord une question.", true);
    return;
  }
  genBtn.disabled = true;
  genBtn.textContent = "Génération en cours…";
  const data = await fetchSuggestions(value, true);
  currentSrcLang = data.source_lang;
  currentTgtLang = data.target_lang;
  sameLangTitle.textContent = `Variantes en ${LANG_NAMES[currentSrcLang] || currentSrcLang}`;
  targetLangTitle.textContent = `Traduction + variantes en ${LANG_NAMES[currentTgtLang] || currentTgtLang}`;
  renderVariantList(sameLangList, data.same_lang_variants, currentSrcLang);
  renderVariantList(targetLangList, data.target_lang_variants, currentTgtLang);
  if (!data.translation_ready) {
    translationStatus.textContent = "Le modèle de traduction se télécharge encore en arrière-plan — traduction indisponible pour l'instant.";
  } else {
    translationStatus.textContent = "";
    await autoTranslateAnswer();
  }
  genBtn.disabled = false;
  genBtn.textContent = "Générer des reformulations + traduction";
});

async function autoTranslateAnswer() {
  const frFilled = answerFr.value.trim();
  const enFilled = answerEn.value.trim();
  let srcLang, tgtLang, srcEl, tgtEl;
  if (frFilled && !enFilled) {
    srcLang = "fr"; tgtLang = "en"; srcEl = answerFr; tgtEl = answerEn;
  } else if (enFilled && !frFilled) {
    srcLang = "en"; tgtLang = "fr"; srcEl = answerEn; tgtEl = answerFr;
  } else {
    return;
  }
  const res = await fetch("/api/translate-text", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text: srcEl.value.trim(), src_lang: srcLang, tgt_lang: tgtLang }),
  });
  const data = await res.json();
  if (data.translated) {
    tgtEl.value = data.translated;
    setStatus(`Réponse traduite automatiquement en ${LANG_NAMES[tgtLang]}.`);
  }
}

saveBtn.addEventListener("click", async () => {
  const value = questionInput.value.trim();
  if (value) {
    const lang = currentSrcLang || "en";
    addSelected(lang, value);
    questionInput.value = "";
    suggestionsBox.classList.add("hidden");
  }

  const answers = {};
  if (answerFr.value.trim()) answers.fr = answerFr.value.trim();
  if (answerEn.value.trim()) answers.en = answerEn.value.trim();

  const questions = {};
  if (selected.fr.length) questions.fr = selected.fr;
  if (selected.en.length) questions.en = selected.en;

  if (!Object.keys(questions).length) {
    setStatus("Ajoutez au moins une question avant d'enregistrer.", true);
    return;
  }

  const res = await fetch("/api/save", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      answers,
      questions,
      group_index: selectedGroupIndex,
      edit_mode: isEditMode,
    }),
  });
  const data = await res.json();
  if (!res.ok) {
    setStatus(data.error || "Erreur lors de l'enregistrement.", true);
    return;
  }
  setStatus("Groupe enregistré avec succès.");
  resetForm();
  renderGroups(data.groups);
});

resetBtn.addEventListener("click", resetForm);

function resetForm() {
  selected = { fr: [], en: [] };
  renderSelected();
  unlockGroup();
  answerFr.value = "";
  answerEn.value = "";
  questionInput.value = "";
  langDetected.textContent = "";
  suggestionsBox.classList.add("hidden");
}

const FULL_LANG_NAMES = { fr: "Français", en: "English" };

function renderGroups(groups) {
  groupsListEl.innerHTML = "";
  if (!groups.length) {
    groupsListEl.innerHTML = "<p>Aucun groupe enregistré pour le moment.</p>";
    return;
  }
  groups.forEach((group, idx) => {
    const card = document.createElement("div");
    card.className = "group-card";

    const header = document.createElement("div");
    header.className = "group-card-header";
    const title = document.createElement("span");
    title.className = "group-card-title";
    title.textContent = `Groupe #${idx}`;
    const btnGroup = document.createElement("div");
    btnGroup.className = "group-card-actions";
    const editBtn = document.createElement("button");
    editBtn.textContent = "Éditer";
    editBtn.className = "small";
    editBtn.onclick = () => editGroup(idx, group);
    const delBtn = document.createElement("button");
    delBtn.textContent = "Supprimer";
    delBtn.className = "small danger";
    delBtn.onclick = async () => {
      const res = await fetch(`/api/group/${idx}`, { method: "DELETE" });
      const data = await res.json();
      if (res.ok) renderGroups(data.groups);
    };
    btnGroup.append(editBtn, delBtn);
    header.append(title, btnGroup);
    card.appendChild(header);

    const body = document.createElement("div");
    body.className = "group-card-langs";
    const langs = new Set([
      ...Object.keys(group.answers || {}),
      ...Object.keys(group.questions || {}),
    ]);
    langs.forEach((lang) => {
      const block = document.createElement("div");
      block.className = "group-lang-block";

      const langLabel = document.createElement("div");
      langLabel.className = "group-lang-label";
      langLabel.textContent = FULL_LANG_NAMES[lang] || lang;
      block.appendChild(langLabel);

      const answerP = document.createElement("p");
      answerP.className = "group-answer-text";
      answerP.textContent = (group.answers || {})[lang] || "(pas de réponse)";
      block.appendChild(answerP);

      const qs = (group.questions || {})[lang] || [];
      if (qs.length) {
        const qLabel = document.createElement("div");
        qLabel.className = "group-questions-label";
        qLabel.textContent = `${qs.length} question${qs.length > 1 ? "s" : ""} associée${qs.length > 1 ? "s" : ""}`;
        block.appendChild(qLabel);

        const ul = document.createElement("ul");
        ul.className = "group-questions-list";
        qs.forEach((q) => {
          const li = document.createElement("li");
          li.textContent = q;
          ul.appendChild(li);
        });
        block.appendChild(ul);
      }

      body.appendChild(block);
    });
    card.appendChild(body);

    groupsListEl.appendChild(card);
  });
}

async function init() {
  const res = await fetch("/api/groups");
  const data = await res.json();
  renderGroups(data.groups);
}

init();
