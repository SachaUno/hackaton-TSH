"use strict";

const STATUS = {
  a_relire:   { label: "Lettre à relire",     waits: "Vous",       tone: "turn",   rank: 0 },
  a_envoyer:  { label: "Lettre à envoyer",    waits: "Vous",       tone: "turn",   rank: 1 },
  a_relancer: { label: "À relancer",          waits: "La famille", tone: "late",   rank: 2 },
  a_generer:  { label: "Lettre à générer",    waits: "Les agents", tone: "agents", rank: 3 },
  en_attente: { label: "En attente du choix", waits: "La famille", tone: "",       rank: 4 },
  en_pause:   { label: "En pause",            waits: "La famille", tone: "late",   rank: 5 },
  terminee:   { label: "Terminée",            waits: "Rien",       tone: "done",   rank: 6 },
};
const CHAPTER_STATE = {
  a_relire: ["À relire", "turn"],
  validee:  ["Validée, à envoyer", "turn"],
  envoyee:  ["Envoyée", ""],
};
const FEEDBACK = { trop_facile: "Trop facile", parfait: "Parfait", trop_dur: "Trop dur" };

let data = null;
let raw = "";
let filter = "toutes";
let query = "";

const main = document.getElementById("main");
const notice = document.getElementById("notice");

/* ---------- Outils ---------- */
function h(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props || {})) {
    if (value === null || value === undefined || value === false) continue;
    if (key === "class") node.className = value;
    else if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else node.setAttribute(key, value === true ? "" : value);
  }
  node.append(...children.flat(Infinity).filter((c) => c !== null && c !== undefined && c !== false));
  return node;
}
const date = (iso, year = false) => iso
  ? new Date(iso + "T12:00:00").toLocaleDateString("fr-FR", { day: "numeric", month: "long", ...(year && { year: "numeric" }) })
  : "Aucune";
const note = (n) => n === null || n === undefined ? "–" : n.toLocaleString("fr-FR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const euros = (n) => n.toLocaleString("fr-FR", { style: "currency", currency: "EUR" });
const plural = (n, one, many) => `${n} ${n > 1 ? many : one}`;
const statusTag = (key) => h("span", { class: `status ${STATUS[key].tone}` }, STATUS[key].label);
const scoreText = (n) => h("span", { class: n !== null && n < data.threshold ? "num low" : "num" }, note(n));
const familyOf = (id) => data.families.find((f) => f.id === id);
const storiesOf = (id) => data.stories.filter((s) => s.family === id);
const chapterLink = (s, c) => `#/chapitre/${s.id}/${c.number}`;

function since(iso) {
  const days = Math.round((new Date(data.today) - new Date(iso)) / 864e5);
  if (days < 14) return plural(days, "jour", "jours");
  if (days < 60) return plural(Math.floor(days / 7), "semaine", "semaines");
  return `${Math.floor(days / 30.4)} mois`;
}

function season(story, large = false) {
  const silent = story.status === "a_relancer" || story.status === "en_pause";
  const stamps = [];
  for (let n = 1; n <= story.season_length; n++) {
    const c = story.chapters.find((x) => x.number === n);
    let kind = "", title = `Chapitre ${n}`;
    if (c) {
      kind = c.state !== "envoyee" ? "pending"
        : silent && n === story.chapter ? "silent"
        : c.score < data.threshold ? "weak" : "sent";
      title = `Chapitre ${n}, ${c.title}, note ${note(c.score)}`;
    } else if (n === story.chapter && story.status === "a_generer") {
      kind = "next";
      title = `Chapitre ${n} à générer`;
    }
    const inner = large ? [h("b", {}, String(n)), c ? note(c.score) : ""] : [];
    stamps.push(large && c
      ? h("a", { class: `stamp ${kind}`, title, href: chapterLink(story, c) }, inner)
      : h("span", { class: `stamp ${kind}`, title }, inner));
  }
  return h("span", { class: large ? "season large" : "season", role: large ? "group" : "img",
    "aria-label": `Chapitre ${story.chapter} sur ${story.season_length}` }, stamps);
}

const legend = () => h("div", { class: "legend" },
  [["sent", "Envoyée"], ["weak", "Envoyée, note sous 4"], ["pending", "Attend votre action"],
   ["next", "À générer"], ["silent", "Sans réponse"], ["", "À venir"]]
    .map(([kind, label]) => h("span", {}, h("i", { class: `stamp ${kind}` }), label)));

function say(message, error = false) {
  notice.textContent = message;
  notice.classList.toggle("error", error);
}

/* ---------- Actions ---------- */
async function load() {
  const response = await fetch("/api/portfolio");
  if (!response.ok) throw new Error("Le serveur du back office ne répond pas.");
  const text = await response.text();
  const changed = text !== raw;
  raw = text;
  data = JSON.parse(text);
  return changed;
}

async function act(story, action, message, comment = "") {
  document.querySelectorAll("button").forEach((b) => (b.disabled = true));
  try {
    const response = await fetch(`/api/stories/${story.id}/actions`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ action, comment }),
    });
    const body = await response.json();
    if (!response.ok) throw new Error(body.error);
    data = body;
    raw = "";
    // Un chapitre renvoyé n'existe plus : on revient à la fiche de la famille.
    if (action === "renvoyer") history.replaceState(null, "", `#/famille/${story.family}`);
    render();
    say(message);
  } catch (error) {
    await load().then(render);
    say(error.message || "L'action n'a pas abouti. Vérifiez que le serveur tourne.", true);
  }
  window.scrollTo(0, 0);
}

const send = (s) => act(s, "envoyer", `Lettre de ${s.name} marquée envoyée. La famille a 7 jours pour répondre.`);
const remind = (s) => act(s, "relancer", `Relance notée pour la famille de ${s.name}.`);

/* ---------- Histoires ---------- */
function queueItem(s) {
  const last = s.chapters[s.chapters.length - 1];
  let why, button;
  if (s.status === "a_relire") {
    why = last.passed
      ? `Note ${note(last.score)} sur 5 après ${plural(last.iterations.length, "itération", "itérations")}.`
      : `Note ${note(last.score)} sur 5, sous le seuil après ${plural(last.iterations.length, "itération", "itérations")}. À vous de trancher.`;
    button = h("a", { class: "button", href: chapterLink(s, last) }, "Relire la lettre");
  } else if (s.status === "a_envoyer") {
    why = "Validée, pas encore partie.";
    button = h("button", { class: "button", onclick: () => send(s) }, "Marquer envoyée");
  } else {
    why = `Sans réponse depuis ${plural(s.days_silent, "jour", "jours")}. ${s.reminders ? `${plural(s.reminders, "relance faite", "relances faites")} sur 3.` : "Pas encore relancée."}`;
    button = h("button", { class: "button secondary", onclick: () => remind(s) }, "Relancer la famille");
  }
  return h("li", {},
    h("span", {}, statusTag(s.status)),
    h("span", { class: "what" },
      h("strong", {}, `${s.name}, chapitre ${s.chapter}`), " ",
      h("a", { href: `#/famille/${s.family}` }, `Famille ${familyOf(s.family).name}`),
      h("span", { class: "why" }, why)),
    button);
}

function storyRows() {
  const needle = query.trim().toLocaleLowerCase("fr");
  return data.stories
    .filter((s) => filter === "toutes" || s.status === filter)
    .filter((s) => !needle || `${s.name} ${familyOf(s.family).name} ${s.universe}`.toLocaleLowerCase("fr").includes(needle))
    .sort((a, b) => STATUS[a.status].rank - STATUS[b.status].rank || a.name.localeCompare(b.name, "fr"))
    .map((s) => h("tr", {},
      h("td", {}, h("a", { href: `#/famille/${s.family}` }, h("strong", {}, s.name)),
        h("span", { class: "sub" }, `${s.universe}, ${s.school}`)),
      h("td", {}, familyOf(s.family).name),
      h("td", { class: "num" }, season(s), ` ${s.chapter} / ${s.season_length}`),
      h("td", {}, statusTag(s.status)),
      h("td", {}, STATUS[s.status].waits),
      h("td", {}, scoreText(s.score), s.trend === "baisse" ? h("span", { class: "sub low" }, "en baisse")
        : s.trend === "hausse" ? h("span", { class: "sub" }, "en hausse") : null),
      h("td", { class: "num" }, date(s.last_sent))));
}

function viewStories() {
  const todo = data.stories.filter((s) => ["a_relire", "a_envoyer", "a_relancer"].includes(s.status))
    .sort((a, b) => STATUS[a.status].rank - STATUS[b.status].rank);
  const count = (key) => data.stories.filter((s) => s.status === key).length;

  const body = h("tbody", {}, storyRows());
  const refresh = () => body.replaceChildren(...storyRows());
  const chips = [["toutes", `Toutes ${data.stories.length}`],
    ...Object.entries(STATUS).filter(([k]) => count(k)).map(([k, v]) => [k, `${v.label} ${count(k)}`])]
    .map(([key, label]) => h("button", { class: "chip", "aria-pressed": String(filter === key),
      onclick: (event) => {
        filter = key;
        chips.forEach((c) => c.setAttribute("aria-pressed", String(c === event.currentTarget)));
        refresh();
      } }, label));

  return [
    h("section", {},
      h("div", { class: "head" },
        h("h1", {}, todo.length ? `${plural(todo.length, "lettre attend", "lettres attendent")} votre action` : "Rien à faire pour le moment"),
        h("p", {}, `${count("a_generer")} à générer par les agents, ${count("en_attente") + count("en_pause")} chez les familles.`)),
      h("div", { class: "panel" }, todo.length
        ? h("ul", { class: "queue" }, todo.map(queueItem))
        : h("p", { class: "empty" }, "Les prochaines lettres à relire apparaîtront ici dès que les agents auront fini."))),
    h("section", {},
      h("div", { class: "head" }, h("h2", {}, "Toutes les histoires")),
      h("div", { class: "filters" }, chips,
        h("input", { class: "search", type: "search", value: query, placeholder: "Enfant, famille, univers",
          "aria-label": "Rechercher une histoire",
          oninput: (event) => { query = event.target.value; refresh(); } })),
      h("div", { class: "panel" },
        h("div", { class: "scroll" }, h("table", {},
          h("thead", {}, h("tr", {}, ["Enfant", "Famille", "Saison", "Statut", "Attend", "Score sur 5", "Dernière lettre"].map((t) => h("th", { scope: "col" }, t)))),
          body)),
        legend())),
  ];
}

/* ---------- Familles ---------- */
function mean(values) {
  const found = values.filter((v) => v !== null);
  return found.length ? found.reduce((a, b) => a + b, 0) / found.length : null;
}

function viewFamilies() {
  const rows = [...data.families].sort((a, b) => a.name.localeCompare(b.name, "fr")).map((f) => {
    const stories = storiesOf(f.id);
    const score = mean(stories.map((s) => s.score));
    return h("tr", {},
      h("td", {}, h("a", { href: `#/famille/${f.id}` }, h("strong", {}, f.name)), h("span", { class: "sub" }, f.parent)),
      h("td", {}, since(f.since), h("span", { class: "sub" }, `depuis le ${date(f.since, true)}`)),
      h("td", {}, stories.map((s) => h("div", {}, `${s.name} `, statusTag(s.status)))),
      h("td", {}, scoreText(score === null ? null : Math.round(score * 100) / 100)),
      h("td", { class: "num" }, String(stories.reduce((n, s) => n + s.chapters.filter((c) => c.state === "envoyee").length, 0))),
      h("td", { class: "num" }, euros(stories.reduce((n, s) => n + s.cost_eur, 0))));
  });
  return [h("section", {},
    h("div", { class: "head" }, h("h1", {}, `${data.families.length} familles abonnées`),
      h("p", {}, `${data.stories.length} histoires en tout.`)),
    h("div", { class: "panel scroll" }, h("table", {},
      h("thead", {}, h("tr", {}, ["Famille", "Abonnée depuis", "Enfants et statut", "Score moyen", "Lettres envoyées", "Coût de génération"].map((t) => h("th", { scope: "col" }, t)))),
      h("tbody", {}, rows))))];
}

function childPanel(s) {
  const rows = [...s.chapters].reverse().map((c) => h("tr", {},
    h("td", { class: "num" }, String(c.number)),
    h("td", {}, h("a", { href: chapterLink(s, c) }, c.title),
      c.choice ? h("span", { class: "sub" }, `Choix : ${c.choice}`) : null),
    h("td", {}, h("span", { class: `status ${CHAPTER_STATE[c.state][1]}` }, CHAPTER_STATE[c.state][0]),
      c.sent_on ? h("span", { class: "sub" }, `le ${date(c.sent_on)}`) : null),
    h("td", {}, scoreText(c.score)),
    h("td", {}, c.feedback ? FEEDBACK[c.feedback] : h("span", { class: "muted" }, "Pas d'avis")),
    h("td", { class: "num" }, String(c.iterations.length)),
    h("td", { class: "num" }, euros(c.cost_eur))));

  const past = s.past.map((p) => `${p.universe}, terminée le ${date(p.ended, true)}`);
  return h("section", { class: "panel" },
    h("div", { class: "child" },
      s.portrait ? h("img", { src: s.portrait, alt: `Portrait de référence de ${s.name}` }) : null,
      h("div", {},
        h("h2", {}, `${s.name}, ${s.age} ans, ${s.school}`), " ", statusTag(s.status),
        h("p", {}, `Univers ${s.universe.toLocaleLowerCase("fr")}, style ${s.style}. ${s.traits}.`),
        past.length ? h("p", {}, `Histoires déjà finies : ${past.join(" ; ")}.`) : null,
        season(s, true),
        h("p", {}, s.score === null ? "Pas encore de chapitre noté." : ["Score de l'histoire : ", scoreText(s.score), " sur 5", s.trend ? `, ${s.trend === "stable" ? "stable" : "en " + s.trend}` : "", "."]))),
    rows.length ? h("div", { class: "scroll" }, h("table", {},
      h("thead", {}, h("tr", {}, ["N°", "Titre et choix de l'enfant", "État", "Note", "Avis de l'enfant", "Itérations", "Coût"].map((t) => h("th", { scope: "col" }, t)))),
      h("tbody", {}, rows)))
      : h("p", { class: "empty" }, "L'histoire n'a pas commencé. Le premier chapitre attend les agents."),
    s.comments.length ? h("div", { class: "block" }, h("h3", {}, "Vos renvois"),
      s.comments.map((c) => h("p", {}, `Chapitre ${c.chapter}, ${date(c.date)} : ${c.text}`))) : null);
}

function viewFamily(id) {
  const f = familyOf(id);
  if (!f) return viewMissing();
  const stories = storiesOf(id);
  const fact = (term, value) => h("div", {}, h("dt", {}, term), h("dd", {}, value));
  return [
    h("p", { class: "crumbs" }, h("a", { href: "#/familles" }, "Familles"), ` / ${f.name}`),
    h("section", {},
      h("div", { class: "head" }, h("h1", {}, `Famille ${f.name}`)),
      h("dl", { class: "panel facts" },
        fact("Abonnée depuis", `${since(f.since)} (${date(f.since, true)})`),
        fact("Parent", f.parent),
        fact("Courriel", `${f.id}@example.org`),
        fact("Ville", f.city),
        fact("Lettres envoyées", String(stories.reduce((n, s) => n + s.chapters.filter((c) => c.state === "envoyee").length, 0))),
        fact("Coût de génération", euros(stories.reduce((n, s) => n + s.cost_eur, 0))))),
    ...stories.map(childPanel),
  ];
}

/* ---------- Chapitre ---------- */
function letter(s, c) {
  if (!c.text) {
    return h("article", { class: "sheet" }, h("h2", {}, c.title),
      h("p", { class: "muted" }, "Le texte de ce chapitre n'est pas conservé dans le jeu fictif. Ses notes et ses coûts restent affichés."));
  }
  const parts = c.text.segments.map((seg) => seg.reader === "child"
    ? h("p", { class: "child-line" }, h("span", { class: "speaker" }, seg.speaker || s.name), seg.text)
    : h("p", {}, seg.speaker ? h("strong", {}, `${seg.speaker} : `) : null, seg.text));

  const images = c.text.illustrations;
  const step = Math.max(1, Math.floor(c.text.segments.length / (images.length + 1)));
  [...images].map((image, i) => [image, i]).reverse().forEach(([image, i]) => {
    parts.splice(Math.min(parts.length, step * (i + 1)), 0, h("figure", {},
      image.url ? [h("img", { src: image.url, alt: image.moment }), h("figcaption", {}, image.moment)]
        : h("div", { class: "slot" }, "Illustration non générée.", h("br"), image.moment)));
  });

  return h("article", { class: "sheet" },
    h("p", { class: "hook" }, c.text.hook),
    parts,
    h("div", { class: "options" }, h("h3", {}, "La suite proposée à l'enfant"),
      h("ol", {}, c.text.options.map((o) => h("li", {}, o)))));
}

function decision(s, c) {
  const current = c.number === s.chapter;
  if (current && s.status === "a_relire") {
    const box = h("textarea", { id: "comment", maxlength: "1000", placeholder: "Exemple : couper la phrase de la médaille en deux." });
    const form = h("div", { class: "send-back", hidden: true },
      h("label", { for: "comment" }, "Ce que les agents doivent corriger"), box,
      h("button", { class: "button secondary", onclick: () => {
        if (!box.value.trim()) { say("Écrivez ce qu'il faut corriger avant de renvoyer le chapitre.", true); box.focus(); return; }
        act(s, "renvoyer", `Chapitre renvoyé aux agents avec votre commentaire. L'histoire de ${s.name} est à générer.`, box.value);
      } }, "Envoyer le renvoi"));
    return [h("h3", {}, "Cette lettre attend votre relecture"),
      h("div", { class: "actions" },
        h("button", { class: "button", onclick: () => act(s, "valider", `Lettre de ${s.name} validée. Elle est à envoyer.`) }, "Valider la lettre"),
        h("button", { class: "button secondary", "aria-expanded": "false", onclick: (event) => {
          form.hidden = !form.hidden;
          event.currentTarget.setAttribute("aria-expanded", String(!form.hidden));
          if (!form.hidden) box.focus();
        } }, "Renvoyer aux agents")),
      form];
  }
  if (current && s.status === "a_envoyer") {
    return [h("h3", {}, "Validée, pas encore partie"),
      h("div", { class: "actions" }, h("button", { class: "button", onclick: () => send(s) }, "Marquer envoyée"))];
  }
  if (current && s.status === "a_relancer") {
    return [h("h3", {}, `Sans réponse depuis ${s.days_silent} jours`),
      h("div", { class: "actions" }, h("button", { class: "button", onclick: () => remind(s) }, "Relancer la famille"))];
  }
  return [h("h3", {}, c.state === "envoyee" ? `Envoyée le ${date(c.sent_on, true)}` : CHAPTER_STATE[c.state][0]),
    h("p", { class: "muted" }, "Aucune action à faire sur ce chapitre.")];
}

function viewChapter(id, number) {
  const s = data.stories.find((x) => x.id === id);
  const c = s && s.chapters.find((x) => x.number === Number(number));
  if (!c) return viewMissing();
  const f = familyOf(s.family);
  const previous = s.chapters.find((x) => x.number === c.number - 1);
  const next = s.chapters.find((x) => x.number === c.number + 1);
  const origin = { agents: "Généré par les agents.", simulation: "Génération simulée par l'écran de démo.", fictif: "Chapitre fictif." }[c.origin];

  const marks = c.marks.map((m) => h("li", {},
    h("span", {}, m.label, m.weight > 1 ? h("span", { class: "muted" }, " (compte double)") : null),
    h("span", { class: m.score < 4 ? "pips weak" : "pips", "aria-hidden": "true" },
      [1, 2, 3, 4, 5].map((i) => h("i", { class: i <= m.score ? "on" : "" }))),
    h("span", { class: "num" }, String(m.score ?? "–")),
    m.remark && m.score < 5 ? h("span", { class: m.score < 4 ? "remark" : "comment" }, m.remark) : null));
  const row = (term, value) => [h("dt", {}, term), h("dd", {}, value)];

  return [
    h("p", { class: "crumbs" }, h("a", { href: "#/" }, "Histoires"), " / ", h("a", { href: `#/famille/${f.id}` }, `Famille ${f.name}`), ` / ${s.name}`),
    h("div", { class: "head" }, h("h1", {}, `${s.name}, chapitre ${c.number} : ${c.title}`), h("p", {}, origin)),
    h("div", { class: "review" },
      h("div", {}, letter(s, c),
        h("div", { class: "pager" },
          previous ? h("a", { href: chapterLink(s, previous) }, `Chapitre ${previous.number}`) : h("span"),
          next ? h("a", { href: chapterLink(s, next) }, `Chapitre ${next.number}`) : h("span"))),
      h("aside", { class: "panel side" },
        h("div", { class: "block" }, decision(s, c)),
        h("div", { class: "block" },
          h("div", { class: c.score < data.threshold ? "score low" : "score" }, note(c.score), h("small", {}, " sur 5")),
          h("p", { class: "muted" }, c.passed ? "Au-dessus du seuil de validation." : "Sous le seuil : moyenne de 4 et aucun critère sous 3."),
          c.review_summary ? h("p", {}, c.review_summary) : null,
          h("ul", { class: "marks" }, marks)),
        h("div", { class: "block" }, h("h3", {}, "Demande de la famille"),
          h("dl", { class: "kv" },
            row("Choix de l'enfant", c.choice || "Début de l'histoire"),
            c.request_feedback ? row("Avis sur la lettre d'avant", FEEDBACK[c.request_feedback]) : null,
            row("Avis sur cette lettre", c.feedback ? FEEDBACK[c.feedback] : "Pas encore d'avis"))),
        h("div", { class: "block" }, h("h3", {}, "Génération"),
          h("dl", { class: "kv" },
            c.iterations.map((i) => row(`Itération ${i.n}`, `${note(i.score)} ${i.passed ? "validée" : "à reprendre"}`)),
            row("Appels d'IA", String(c.ai_calls)),
            row("Durée", `${c.duration_s} s`),
            row("Coût", euros(c.cost_eur)))))),
  ];
}

const viewMissing = () => [h("div", { class: "head" }, h("h1", {}, "Page introuvable")),
  h("p", {}, h("a", { href: "#/" }, "Revenir aux histoires"))];

/* ---------- Routage ---------- */
function render() {
  const [, page, a, b] = location.hash.split("/");
  const view = page === "familles" ? viewFamilies()
    : page === "famille" ? viewFamily(a)
    : page === "chapitre" ? viewChapter(a, b)
    : viewStories();
  main.replaceChildren(...view.flat());
  const tab = page === "familles" || page === "famille" ? "familles" : "histoires";
  document.querySelectorAll("[data-tab]").forEach((link) =>
    link.dataset.tab === tab ? link.setAttribute("aria-current", "page") : link.removeAttribute("aria-current"));
  document.getElementById("today").textContent = `Au ${date(data.today, true)}, familles et historique fictifs`;
}

async function refresh(force) {
  try {
    const changed = await load();
    // Ne pas effacer une saisie en cours quand une génération arrive.
    const typing = main.querySelector("textarea")?.value || document.activeElement?.matches("input, textarea");
    if (force || (changed && !typing)) render();
  } catch (error) {
    say("Le serveur du back office ne répond pas. Relancez python backoffice/server.py.", true);
  }
}

addEventListener("hashchange", () => { say(""); window.scrollTo(0, 0); refresh(true); });
setInterval(() => refresh(false), 5000);
refresh(true);
