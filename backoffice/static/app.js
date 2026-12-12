"use strict";

const STATUS = {
  a_relire:   { label: "À relire",            tone: "turn",   rank: 0, group: "faire" },
  a_envoyer:  { label: "À envoyer",           tone: "turn",   rank: 1, group: "faire" },
  a_relancer: { label: "À relancer",          tone: "late",   rank: 2, group: "faire" },
  a_generer:  { label: "À générer",           tone: "agents", rank: 3, group: "agents" },
  en_attente: { label: "En attente du choix", tone: "",       rank: 4, group: "attente" },
  en_pause:   { label: "En pause",            tone: "late",   rank: 5, group: "attente" },
  terminee:   { label: "Terminée",            tone: "",       rank: 6, group: "fini" },
};
const CHAPTER_STATE = {
  a_relire: ["À relire", "turn"],
  validee:  ["À envoyer", "turn"],
  envoyee:  ["Envoyée", ""],
};
const FEEDBACK = { trop_facile: "Trop facile", parfait: "Parfait", trop_dur: "Trop dur" };

let data = null;
let raw = "";
let lastHash = null;
const ui = { familyFilter: "toutes", familyQuery: "", storyFilter: "toutes", open: {} };

const main = document.getElementById("contenu");
const avis = document.getElementById("avis");
const nav = document.getElementById("nav");
const voile = document.getElementById("voile-nav");
const menuButton = document.getElementById("btn-menu");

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
function ic(name) {
  const node = h("span", { class: "ic", "aria-hidden": "true" });
  node.innerHTML = ICONS[name]; // SVG locaux de icons.js, jamais une donnée saisie
  return node;
}
const date = (iso, options = { day: "numeric", month: "long" }) =>
  iso ? new Date(iso + "T12:00:00").toLocaleDateString("fr-FR", options) : "Aucune";
const longDate = (iso) => date(iso, { day: "numeric", month: "long", year: "numeric" });
const shortDate = (iso) => date(iso, { day: "numeric", month: "short" });
const note = (n) => n === null || n === undefined ? "–" : n.toLocaleString("fr-FR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const euros = (n) => n.toLocaleString("fr-FR", { style: "currency", currency: "EUR" });
const plural = (n, one, many) => `${n} ${n > 1 ? many : one}`;
const mean = (values) => {
  const found = values.filter((v) => v !== null && v !== undefined);
  return found.length ? Math.round(found.reduce((a, b) => a + b, 0) / found.length * 100) / 100 : null;
};
// Élision : « d’Adam », « de Léo ».
const de = (name) => /^[aàâeéèêiîïoôuûyh]/i.test(name) ? `d'${name}` : `de ${name}`;
const familyOf = (id) => data.families.find((f) => f.id === id);
const storiesOf = (id) => data.stories.filter((s) => s.family === id).sort((a, b) => STATUS[a.status].rank - STATUS[b.status].rank);
const chapterLink = (s, c) => `#/chapitre/${s.id}/${c.number}`;
const lastChapter = (s) => s.chapters[s.chapters.length - 1];
const sentCount = (stories) => stories.reduce((n, s) => n + s.chapters.filter((c) => c.state === "envoyee").length, 0);
const cost = (stories) => stories.reduce((n, s) => n + s.cost_eur, 0);

function since(iso) {
  const days = Math.round((new Date(data.today) - new Date(iso)) / 864e5);
  if (days < 14) return plural(days, "jour", "jours");
  if (days < 60) return plural(Math.floor(days / 7), "semaine", "semaines");
  return `${Math.floor(days / 30.4)} mois`;
}

const level = (score) => score === null ? ["", "Pas encore noté"]
  : score < data.threshold ? ["j-bas", "Sous le seuil de 4"]
  : score < 4.4 ? ["j-moyen", "Au-dessus du seuil"]
  : ["j-haut", "Très bonne qualité"];
const gauge = (score) => h("span", { class: `jauge ${level(score)[0]}`, "aria-hidden": "true" }, h("i"), h("i"), h("i"));
const low = (score) => score !== null && score < data.threshold;
const grade = (score) => h("span", { class: low(score) ? "note def" : "note" }, gauge(score), note(score));
const bigScore = (score) => h("div", { class: low(score) ? "f-score def" : "f-score" }, note(score), h("small", {}, "/5"));
const pill = ([label, tone]) => h("span", { class: `statut ${tone}` }, label);
const statusPill = (key) => pill([STATUS[key].label, STATUS[key].tone]);
function trendTag(trend) {
  if (!trend) return null;
  const [icon, label] = { hausse: ["trend-up", "en hausse"], baisse: ["trend-down", "en baisse"], stable: ["equals", "stable"] }[trend];
  return h("span", { class: `var v-${trend}` }, ic(icon), label);
}

let toastTimer;
function say(message, error = false) {
  clearTimeout(toastTimer);
  avis.classList.toggle("erreur", error);
  avis.replaceChildren(...(message ? [ic(error ? "warning" : "check-circle"), h("span", {}, message)] : []));
  if (message && !error) toastTimer = setTimeout(() => avis.replaceChildren(), 6000);
}

/* ---------- Saison ---------- */
function stepKind(story, n) {
  const c = story.chapters.find((x) => x.number === n);
  if (c) {
    if (c.state !== "envoyee") return ["action-due", "attend votre action"];
    if (n === story.chapter && (story.status === "a_relancer" || story.status === "en_pause")) return ["silence", "sans réponse"];
    return low(c.score) ? ["faible", "envoyée sous le seuil"] : ["envoyee", "envoyée"];
  }
  if (n === story.chapter && story.status === "a_generer") return ["generer", "à générer"];
  return ["", "à venir"];
}

function season(story, mini = false) {
  const steps = Array.from({ length: story.season_length }, (_, i) => {
    const n = i + 1;
    const c = story.chapters.find((x) => x.number === n);
    const [kind, words] = stepKind(story, n);
    const title = `Chapitre ${n}, ${words}${c ? `, note ${note(c.score)}` : ""}`;
    const bar = h("i", { class: `pas ${kind}` });
    if (mini) return h("span", { title }, bar);
    const inner = [bar, h("b", {}, String(n)), h("span", { class: "val" }, c ? note(c.score) : "")];
    return c ? h("a", { href: chapterLink(story, c), title, "aria-label": title }, inner) : h("span", { title }, inner);
  });
  return h("span", { class: mini ? "saison mini" : "saison", role: mini ? "img" : "group",
    "aria-label": `Saison, chapitre ${story.chapter} sur ${story.season_length}` }, steps);
}

const legend = () => h("div", { class: "legende" },
  [["envoyee", "Envoyée"], ["faible", "Envoyée sous le seuil"], ["action-due", "Attend votre action"],
   ["generer", "À générer"], ["silence", "Sans réponse"], ["", "À venir"]]
    .map(([kind, label]) => h("span", {}, h("i", { class: `pas ${kind}` }), label)));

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
  main.querySelectorAll("button").forEach((b) => (b.disabled = true));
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
}

const validate = (s) => act(s, "valider", `Lettre ${de(s.name)} validée. Elle est à envoyer.`);
const send = (s) => act(s, "envoyer", `Lettre ${de(s.name)} marquée envoyée. La famille a 7 jours pour répondre.`);
const remind = (s) => act(s, "relancer", `Relance notée pour la famille ${de(s.name)}.`);

const button = (label, icon, onclick, kind = "btn-p") =>
  h("button", { type: "button", class: `btn ${kind}`, onclick }, ic(icon), label);
const linkButton = (label, icon, href, kind = "btn-p") => h("a", { class: `btn ${kind}`, href }, ic(icon), label);

/* ---------- Liste des familles ---------- */
function reason(s) {
  switch (s.status) {
    case "a_relire": return `Chapitre ${s.chapter} ${de(s.name)} à relire`;
    case "a_envoyer": return `Lettre ${de(s.name)} validée, à envoyer`;
    case "a_relancer": return `${s.name} sans réponse depuis ${plural(s.days_silent, "jour", "jours")}`;
    case "a_generer": return `Chapitre ${s.chapter} ${de(s.name)} chez les agents`;
    case "en_attente": return `${s.name} choisit la suite`;
    case "en_pause": return `Histoire ${de(s.name)} en pause`;
    default: return `Saison ${de(s.name)} terminée`;
  }
}

function sortedFamilies() {
  return [...data.families].sort((a, b) =>
    STATUS[storiesOf(a.id)[0].status].rank - STATUS[storiesOf(b.id)[0].status].rank || a.name.localeCompare(b.name, "fr"));
}

const inFilter = (family, filter) => filter === "toutes" || storiesOf(family.id).some((s) => STATUS[s.status].group === filter);

function familyRows(current) {
  const needle = ui.familyQuery.trim().toLocaleLowerCase("fr");
  const found = sortedFamilies()
    .filter((f) => inFilter(f, ui.familyFilter))
    .filter((f) => !needle || [f.name, f.parent, f.city, ...storiesOf(f.id).map((s) => s.name)]
      .join(" ").toLocaleLowerCase("fr").includes(needle));
  if (!found.length) return [h("p", { class: "vide" }, "Aucune famille ne correspond. Videz la recherche ou changez de filtre.")];
  return found.map((f) => {
    const stories = storiesOf(f.id);
    const top = stories[0];
    const score = mean(stories.map((s) => s.score));
    const late = stories.some((s) => s.status === "a_relancer" || s.status === "en_pause");
    return h("a", { class: "ligne", href: `#/famille/${f.id}`, "aria-current": f.id === current ? "true" : null },
      h("span", { class: "score-bloc" }, h("span", { class: low(score) ? "score-n def" : "score-n" }, note(score)), gauge(score)),
      h("span", { class: "ligne-txt" },
        h("span", { class: "ligne-nom" }, f.name, late ? h("span", { class: "alerte-pt", title: "Famille sans réponse" }, ic("warning")) : null),
        h("span", { class: "motif" }, reason(top))),
      h("span", { class: "ligne-droite" }, statusPill(top.status), trendTag(top.trend)));
  });
}

function register(current) {
  const body = h("div", { class: "registre-corps" }, familyRows(current));
  const filters = [["toutes", "Toutes"], ["faire", "À faire"], ["attente", "En attente"], ["agents", "Aux agents"]];
  const tabs = filters.map(([key, label]) => h("button", { type: "button", "aria-pressed": String(ui.familyFilter === key),
    onclick: (event) => {
      ui.familyFilter = key;
      tabs.forEach((t) => t.setAttribute("aria-pressed", String(t === event.currentTarget)));
      body.replaceChildren(...familyRows(current));
    } }, label, h("span", { class: "n" }, String(data.families.filter((f) => inFilter(f, key)).length))));

  return h("section", { class: "registre", "aria-label": "Familles" },
    h("div", { class: "reg-tete" }, h("label", { class: "recherche" }, ic("magnifying-glass"),
      h("input", { type: "search", value: ui.familyQuery, placeholder: "Rechercher une famille ou un enfant",
        "aria-label": "Rechercher une famille ou un enfant",
        oninput: (event) => { ui.familyQuery = event.target.value; body.replaceChildren(...familyRows(current)); } }))),
    h("div", { class: "reg-filtres onglets", role: "group", "aria-label": "Filtrer les familles" }, tabs),
    body);
}

/* ---------- Fiche famille ---------- */
function suggestion(s) {
  const c = lastChapter(s);
  const count = c ? plural(c.iterations.length, "itération", "itérations") : "";
  const review = (label) => c ? linkButton(label, "envelope-simple", chapterLink(s, c), "btn-s") : null;
  switch (s.status) {
    case "a_relire": return {
      title: `Relire le chapitre ${s.chapter} ${de(s.name)}`,
      text: c.passed ? `Le relecteur donne ${note(c.score)} sur 5 après ${count}. Rien ne part sans votre validation.`
        : `Le relecteur donne ${note(c.score)} sur 5 après ${count}, sous le seuil. À vous de trancher.`,
      buttons: [linkButton("Relire la lettre", "envelope-simple", chapterLink(s, c))],
    };
    case "a_envoyer": return {
      title: `Envoyer la lettre ${de(s.name)}`,
      text: `Le chapitre ${s.chapter} est validé et n'est pas encore parti.`,
      buttons: [button("Marquer envoyée", "paper-plane-tilt", () => send(s)), review("Revoir la lettre")],
    };
    case "a_relancer": return {
      title: `Relancer la famille pour ${s.name}`,
      text: `Pas de choix depuis ${plural(s.days_silent, "jour", "jours")}. ${s.reminders ? `${plural(s.reminders, "relance déjà faite", "relances déjà faites")} sur 3.` : "Aucune relance pour l'instant."} Après 3 relances, l'histoire se met en pause.`,
      buttons: [button("Noter la relance", "arrows-clockwise", () => remind(s)), review("Revoir la dernière lettre")],
    };
    case "a_generer": return {
      title: `Les agents écrivent le chapitre ${s.chapter} ${de(s.name)}`,
      text: "La lettre apparaîtra ici dès qu'elle sera prête à relire.",
      buttons: [review("Revoir la dernière lettre")],
    };
    case "en_attente": return {
      title: `Attendre le choix ${de(s.name)}`,
      text: `Lettre envoyée le ${date(s.last_sent)}. La relance devient possible après 7 jours.`,
      buttons: [review("Revoir la dernière lettre")],
    };
    case "en_pause": return {
      title: `L'histoire ${de(s.name)} est en pause`,
      text: "Trois relances sont restées sans réponse.",
      buttons: [review("Revoir la dernière lettre")],
    };
    default: return {
      title: `La saison ${de(s.name)} est terminée`,
      text: "Aucune lettre à préparer.",
      buttons: [review("Revoir la dernière lettre")],
    };
  }
}

function actionCard(stories) {
  const [top, ...rest] = stories;
  const { title, text, buttons } = suggestion(top);
  const also = rest.filter((s) => STATUS[s.status].group === "faire");
  return h("section", { class: "action" },
    h("div", { class: "action-haut" }, h("h3", {}, "Action suggérée"),
      h("span", {}, `Chapitre ${top.chapter} sur ${top.season_length}`)),
    h("p", { class: "action-titre" }, title),
    h("p", { class: "action-texte" }, text),
    h("div", { class: "action-boutons" }, buttons),
    also.length ? h("ul", { class: "action-autres" }, also.map((s) => h("li", {}, `Aussi à faire : ${reason(s)}. `,
      lastChapter(s) ? h("a", { href: chapterLink(s, lastChapter(s)) }, "Ouvrir la lettre") : null))) : null);
}

function signal(label, weight, value, remark) {
  return h("div", { class: "sig" },
    h("span", { class: "poids", title: `Coefficient ${weight}` }, `×${weight}`),
    h("span", { class: "sig-txt" }, h("span", { class: "cat" }, label), remark ? h("span", { class: "det" }, remark) : null),
    h("span", { class: low(value) ? "sig-pts faible" : "sig-pts" },
      h("span", { class: "sig-barre", "aria-hidden": "true" }, h("i", { style: `width:${(value || 0) * 20}%` })),
      h("span", { class: "pts" }, value === null || value === undefined ? "–" : value.toLocaleString("fr-FR", { maximumFractionDigits: 1 }))));
}

function composition(s, openByDefault) {
  if (!s.chapters.length) return null;
  const open = ui.open[s.id] ?? openByDefault;
  const rows = s.chapters[0].marks.map((m, i) => {
    const value = mean(s.chapters.map((c) => c.marks[i].score));
    const remark = [...s.chapters].reverse().map((c) => c.marks[i]).find((x) => x.remark && x.score < 5)?.remark;
    return signal(m.label, m.weight, value, remark);
  });
  const body = h("div", { hidden: !open }, rows,
    h("div", { class: "sig-total" }, h("span", {}, `Moyenne pondérée sur ${plural(s.chapters.length, "chapitre", "chapitres")}`), h("strong", {}, note(s.score))));
  return h("div", { class: "bloc" },
    h("button", { type: "button", class: "repli", "aria-expanded": String(open), onclick: (event) => {
      ui.open[s.id] = body.hidden;
      body.hidden = !body.hidden;
      event.currentTarget.setAttribute("aria-expanded", String(!body.hidden));
    } }, ic("caret-down"), `Composition de la note ${de(s.name)}`),
    body);
}

const rowLink = (href) => (event) => { if (!event.target.closest("a")) location.hash = href; };

function childBlock(s, only) {
  const rows = [...s.chapters].reverse().map((c) => h("tr", { class: "cliquable", onclick: rowLink(chapterLink(s, c)) },
    h("td", {}, String(c.number)),
    h("td", {}, h("a", { href: chapterLink(s, c) }, c.title), c.choice ? h("span", { class: "det-l" }, `Choix : ${c.choice}`) : null),
    h("td", {}, pill(CHAPTER_STATE[c.state]), c.sent_on ? h("span", { class: "det-l" }, shortDate(c.sent_on)) : null),
    h("td", {}, grade(c.score)),
    h("td", { class: "col-avis" }, c.feedback ? FEEDBACK[c.feedback] : h("span", { class: "mut" }, "Aucun"))));

  return h("section", { class: "bloc", "aria-label": s.name },
    h("div", { class: "titre-bloc" },
      s.portrait ? h("img", { class: "portrait", src: s.portrait, alt: `Portrait de référence de ${s.name}` }) : null,
      h("h3", {}, `${s.name}, ${s.age} ans`),
      h("span", { class: "sous" }, `${s.school}, univers ${s.universe.toLocaleLowerCase("fr")}, style ${s.style}`),
      statusPill(s.status)),
    h("p", { class: "enfant-texte" }, `${s.traits}.`),
    season(s),
    h("p", { class: "note-histoire" }, "Note de l'histoire", grade(s.score), trendTag(s.trend)),
    rows.length ? h("div", { class: "defile-x" }, h("table", { class: "tableau" },
      h("thead", {}, h("tr", {}, ["N°", "Chapitre", "État", "Note"].map((t) => h("th", { scope: "col" }, t)),
        h("th", { scope: "col", class: "col-avis" }, "Avis de l'enfant"))),
      h("tbody", {}, rows)))
      : h("p", { class: "mut" }, "L'histoire n'a pas commencé. Le premier chapitre attend les agents."),
    composition(s, only));
}

const field = (term, value) => h("div", { class: "champ" }, h("dt", {}, term), h("dd", {}, value));

function timeline(f, stories) {
  const events = [{ date: f.since, kind: "Abonnement", text: "Début de l'abonnement" }];
  stories.forEach((s) => {
    s.chapters.filter((c) => c.sent_on).forEach((c) =>
      events.push({ date: c.sent_on, kind: "Envoyée", text: `Chapitre ${c.number} ${de(s.name)}, « ${c.title} »` }));
    s.comments.forEach((c) =>
      events.push({ date: c.date, kind: "Renvoi", text: `Chapitre ${c.chapter} ${de(s.name)} : ${c.text}` }));
  });
  events.sort((a, b) => b.date.localeCompare(a.date));
  const shown = events.length > 7 ? [...events.slice(0, 6), events[events.length - 1]] : events;
  return h("section", { class: "bloc" },
    h("div", { class: "titre-bloc" }, h("h3", { class: "petit" }, "Historique"),
      events.length > shown.length ? h("span", { class: "sous" }, "Derniers événements et abonnement") : null),
    h("ul", { class: "historique" }, shown.map((e) => h("li", {},
      h("span", { class: "d", title: longDate(e.date) }, shortDate(e.date)),
      h("span", { class: "t" }, e.kind),
      h("span", {}, e.text)))));
}

function familySheet(f) {
  const stories = storiesOf(f.id);
  const score = mean(stories.map((s) => s.score));
  const late = stories.find((s) => s.status === "a_relancer" || s.status === "en_pause");
  const past = stories.flatMap((s) => s.past.map((p) => `${s.name} : ${p.universe.toLocaleLowerCase("fr")}, finie le ${longDate(p.ended)}`));
  const lastSent = stories.map((s) => s.last_sent).filter(Boolean).sort().pop();

  return h("div", { class: "fiche-in" },
    h("a", { class: "btn btn-s retour-liste", href: "#/" }, ic("arrow-left"), "Toutes les familles"),
    h("header", { class: "f-tete" }, bigScore(score),
      h("div", { class: "f-id" },
        h("h2", {}, `Famille ${f.name}`),
        h("div", { class: "f-meta" }, h("span", { class: "palier" }, gauge(score), level(score)[1]),
          stories.length === 1 ? trendTag(stories[0].trend) : null,
          h("span", {}, `${stories.map((s) => s.name).join(" et ")}, ${f.city}`)),
        late ? h("p", { class: "f-alerte" }, ic("warning"), `Sans réponse depuis ${plural(late.days_silent, "jour", "jours")}`) : null,
        h("div", { class: "f-contact" },
          h("strong", {}, f.parent),
          h("span", {}, `${f.id}@example.org`),
          h("span", {}, `Abonnée depuis ${since(f.since)}`)))),
    actionCard(stories),
    stories.map((s) => childBlock(s, stories.length === 1)),
    h("section", { class: "bloc" },
      h("div", { class: "titre-bloc" }, h("h3", { class: "petit" }, "Abonnement")),
      h("dl", { class: "contexte" },
        field("Abonnée depuis le", longDate(f.since)),
        field("Lettres envoyées", String(sentCount(stories))),
        field("Dernière lettre", lastSent ? longDate(lastSent) : "Aucune"),
        field("Relances en cours", String(stories.reduce((n, s) => n + s.reminders, 0))),
        field("Coût de génération", euros(cost(stories))),
        field("Histoires déjà finies", past.length ? past.join(" ; ") : "Aucune"))),
    timeline(f, stories));
}

/* ---------- Lettre ---------- */
function letter(s, c) {
  if (!c.text) {
    return h("article", { class: "lettre" }, h("h3", { class: "accroche" }, c.title),
      h("p", { class: "mut" }, "Le texte de ce chapitre n'est pas conservé dans le jeu fictif. Ses notes et ses coûts restent affichés."));
  }
  const parts = c.text.segments.map((seg) => seg.reader === "child"
    ? h("p", { class: "replique" }, h("span", { class: "qui" }, seg.speaker || s.name), seg.text)
    : h("p", {}, seg.speaker ? h("strong", {}, `${seg.speaker} : `) : null, seg.text));

  const images = c.text.illustrations;
  const step = Math.max(1, Math.floor(c.text.segments.length / (images.length + 1)));
  images.map((image, i) => [image, i]).reverse().forEach(([image, i]) => {
    parts.splice(Math.min(parts.length, step * (i + 1)), 0, h("figure", {},
      image.url ? [h("img", { src: image.url, alt: image.moment }), h("figcaption", {}, image.moment)]
        : h("div", { class: "emplacement" }, "Illustration non générée.", h("br"), image.moment)));
  });

  return h("article", { class: "lettre" },
    h("p", { class: "accroche" }, c.text.hook),
    parts,
    h("div", { class: "suite" }, h("h4", {}, "La suite proposée à l'enfant"),
      h("ol", {}, c.text.options.map((o) => h("li", {}, o)))));
}

function footer(s, c) {
  if (c.number !== s.chapter) return null;
  if (s.status === "a_relire") {
    const box = h("textarea", { id: "commentaire", class: "zone", maxlength: "1000", placeholder: "Exemple : couper la phrase de la médaille en deux." });
    const form = h("div", { class: "renvoi", hidden: true },
      h("label", { class: "etiq", for: "commentaire" }, "Ce que les agents doivent corriger"), box,
      button("Envoyer le renvoi", "paper-plane-tilt", () => {
        if (!box.value.trim()) { say("Écrivez ce qu'il faut corriger avant de renvoyer le chapitre.", true); box.focus(); return; }
        act(s, "renvoyer", `Chapitre renvoyé aux agents avec votre commentaire. L'histoire ${de(s.name)} est à générer.`, box.value);
      }, "btn-s"));
    const toggle = button("Renvoyer aux agents", "arrows-clockwise", () => {
      form.hidden = !form.hidden;
      toggle.setAttribute("aria-expanded", String(!form.hidden));
      if (!form.hidden) box.focus();
    }, "btn-s");
    toggle.setAttribute("aria-expanded", "false");
    return [form, h("div", { class: "pied-boutons" }, button("Valider la lettre", "check", () => validate(s)), toggle,
      h("span", { class: "mut" }, "Rien ne part à la famille sans votre validation."))];
  }
  if (s.status === "a_envoyer") {
    return h("div", { class: "pied-boutons" }, button("Marquer envoyée", "paper-plane-tilt", () => send(s)),
      h("span", { class: "mut" }, "Validée, pas encore partie."));
  }
  if (s.status === "a_relancer") {
    return h("div", { class: "pied-boutons" }, button("Noter la relance", "arrows-clockwise", () => remind(s)),
      h("span", { class: "mut" }, `Sans réponse depuis ${plural(s.days_silent, "jour", "jours")}.`));
  }
  return null;
}

function chapterSheet(s, c) {
  const f = familyOf(s.family);
  const previous = s.chapters.find((x) => x.number === c.number - 1);
  const next = s.chapters.find((x) => x.number === c.number + 1);
  const origin = { agents: "Généré par les agents.", simulation: "Génération simulée par l'écran de démo.", fictif: "Chapitre fictif." }[c.origin];
  const foot = footer(s, c);

  return h("div", { class: "fiche-in brouillon" },
    h("a", { class: "btn btn-s retour-liste", href: "#/" }, ic("arrow-left"), "Toutes les familles"),
    h("p", { class: "fil-int" }, h("a", { href: `#/famille/${f.id}` }, `Famille ${f.name}`), `, chapitre ${c.number} ${de(s.name)}`),
    h("div", { class: "brouillon-tete" }, h("h2", {}, c.title), pill(CHAPTER_STATE[c.state]),
      c.sent_on ? h("span", { class: "sous" }, `Envoyée le ${longDate(c.sent_on)}`) : null),
    h("div", { class: "resume" }, bigScore(c.score),
      h("div", {},
        h("span", { class: "palier" }, gauge(c.score), c.passed ? "Validée par le relecteur" : "Sous le seuil : moyenne de 4 et aucun critère sous 3"),
        c.review_summary ? h("p", {}, c.review_summary) : null,
        h("p", { class: "sous" }, origin))),
    letter(s, c),
    h("div", { class: "pager" },
      previous ? h("a", { href: chapterLink(s, previous) }, `Chapitre ${previous.number}`) : h("span"),
      next ? h("a", { href: chapterLink(s, next) }, `Chapitre ${next.number}`) : h("span")),
    h("section", { class: "bloc" },
      h("div", { class: "titre-bloc" }, h("h3", { class: "petit" }, "Notes du relecteur")),
      c.marks.map((m) => signal(m.label, m.weight, m.score, m.score < 5 ? m.remark : "")),
      h("div", { class: "sig-total" }, h("span", {}, "Moyenne pondérée"), h("strong", {}, note(c.score)))),
    h("section", { class: "bloc" },
      h("div", { class: "titre-bloc" }, h("h3", { class: "petit" }, "Demande de la famille")),
      h("dl", { class: "contexte" },
        field("Choix de l'enfant", c.choice || "Début de l'histoire"),
        field("Avis sur cette lettre", c.feedback ? FEEDBACK[c.feedback] : "Pas encore d'avis"),
        c.request_feedback ? field("Avis sur la lettre d'avant", FEEDBACK[c.request_feedback]) : null)),
    h("section", { class: "bloc" },
      h("div", { class: "titre-bloc" }, h("h3", { class: "petit" }, "Génération"),
        h("span", { class: "sous" }, `${plural(c.ai_calls, "appel d'IA", "appels d'IA")}, ${c.duration_s} s, ${euros(c.cost_eur)}`)),
      h("div", { class: "defile-x" }, h("table", { class: "tableau" },
        h("thead", {}, h("tr", {}, ["Itération", "Note", "Verdict"].map((t) => h("th", { scope: "col" }, t)))),
        h("tbody", {}, c.iterations.map((i) => h("tr", {}, h("td", {}, String(i.n)), h("td", {}, grade(i.score)),
          h("td", {}, i.passed ? "Validée" : "À reprendre"))))))),
    foot ? h("div", { class: "pied" }, foot) : null);
}

function viewDay(page, a, b) {
  let family = null, sheet = null;
  if (page === "chapitre") {
    const s = data.stories.find((x) => x.id === a);
    const c = s && s.chapters.find((x) => x.number === Number(b));
    if (c) { family = s.family; sheet = chapterSheet(s, c); }
  } else {
    const found = page === "famille" ? familyOf(a) : sortedFamilies()[0];
    if (found) { family = found.id; sheet = familySheet(found); }
  }
  if (!sheet) sheet = h("div", { class: "fiche-in" }, h("p", {}, "Cette page n'existe plus. ", h("a", { href: "#/" }, "Revenir aux familles")));
  return h("div", { class: page ? "journee avec-fiche" : "journee" }, register(family), h("div", { class: "fiche" }, sheet));
}

/* ---------- Familles ---------- */
const kpi = (label, value) => h("div", { class: "kpi" }, h("dt", {}, label), h("dd", {}, value));

function viewFamilies() {
  const rows = [...data.families].sort((a, b) => a.name.localeCompare(b.name, "fr")).map((f) => {
    const stories = storiesOf(f.id);
    return h("tr", { class: "cliquable", onclick: rowLink(`#/famille/${f.id}`) },
      h("td", {}, h("a", { href: `#/famille/${f.id}` }, f.name), h("span", { class: "det-l" }, `${f.parent}, ${f.city}`)),
      h("td", {}, since(f.since), h("span", { class: "det-l" }, `depuis le ${longDate(f.since)}`)),
      h("td", {}, stories.map((s) => h("div", {}, `${s.name} `, statusPill(s.status)))),
      h("td", {}, grade(mean(stories.map((s) => s.score)))),
      h("td", {}, String(sentCount(stories))),
      h("td", {}, euros(cost(stories))));
  });
  return h("div", { class: "page" },
    h("dl", { class: "kpis" },
      kpi("familles abonnées", String(data.families.length)),
      kpi("note moyenne des histoires, sur 5", note(mean(data.stories.map((s) => s.score)))),
      kpi("lettres envoyées", String(sentCount(data.stories))),
      kpi("coût de génération", euros(cost(data.stories)))),
    h("div", { class: "defile-x" }, h("table", { class: "tableau" },
      h("thead", {}, h("tr", {}, ["Famille", "Abonnement", "Enfants", "Note", "Lettres", "Coût"].map((t) => h("th", { scope: "col" }, t)))),
      h("tbody", {}, rows))));
}

/* ---------- Histoires ---------- */
function storyRows() {
  return data.stories
    .filter((s) => ui.storyFilter === "toutes" || STATUS[s.status].group === ui.storyFilter)
    .sort((a, b) => STATUS[a.status].rank - STATUS[b.status].rank || a.name.localeCompare(b.name, "fr"))
    .map((s) => h("tr", { class: "cliquable", onclick: rowLink(`#/famille/${s.family}`) },
      h("td", {}, h("a", { href: `#/famille/${s.family}` }, s.name), h("span", { class: "det-l" }, `${s.universe}, famille ${familyOf(s.family).name}`)),
      h("td", {}, season(s, true), h("span", { class: "det-l" }, `Chapitre ${s.chapter} sur ${s.season_length}`)),
      h("td", {}, statusPill(s.status)),
      h("td", {}, grade(s.score), h("div", {}, trendTag(s.trend))),
      h("td", {}, s.last_sent ? shortDate(s.last_sent) : "Aucune")));
}

function viewStories() {
  const body = h("tbody", {}, storyRows());
  const groups = [["toutes", "Toutes"], ["faire", "À faire"], ["attente", "En attente"], ["agents", "Aux agents"], ["fini", "Terminées"]];
  const tabs = groups.map(([key, label]) => h("button", { type: "button", "aria-pressed": String(ui.storyFilter === key),
    onclick: (event) => {
      ui.storyFilter = key;
      tabs.forEach((t) => t.setAttribute("aria-pressed", String(t === event.currentTarget)));
      body.replaceChildren(...storyRows());
    } }, label, h("span", { class: "n" }, String(data.stories.filter((s) => key === "toutes" || STATUS[s.status].group === key).length))));
  return h("div", { class: "page" },
    h("div", {},
      h("div", { class: "onglets", role: "group", "aria-label": "Filtrer les histoires" }, tabs),
      h("div", { class: "defile-x" }, h("table", { class: "tableau" },
        h("thead", {}, h("tr", {}, ["Enfant", "Saison", "Statut", "Note sur 5", "Dernière lettre"].map((t) => h("th", { scope: "col" }, t)))),
        body)),
      legend()));
}

/* ---------- Routage ---------- */
function renderNav(section) {
  const todo = data.stories.filter((s) => STATUS[s.status].group === "faire").length;
  const links = [
    ["journee", "#/", "list-checks", "Ma journée", todo, `${todo} actions à faire`],
    ["familles", "#/familles", "users-three", "Familles", data.families.length, `${data.families.length} familles`],
    ["histoires", "#/histoires", "envelope-simple", "Histoires", data.stories.length, `${data.stories.length} histoires`],
  ];
  document.getElementById("liens").replaceChildren(...links.map(([key, href, icon, label, count, title]) =>
    h("a", { class: "nav-lien", href, title: label, "aria-current": key === section ? "page" : null },
      ic(icon), h("span", { class: "t" }, label), h("span", { class: "nav-compte", title }, String(count)))));
}

function render() {
  const [, page = "", a, b] = location.hash.split("/");
  // Sur la même page, on garde la position de lecture de la liste et de la fiche.
  const same = lastHash === location.hash;
  const panes = [".registre-corps", ".fiche"];
  const scroll = panes.map((sel) => (same && main.querySelector(sel)?.scrollTop) || 0);
  const listScroll = main.querySelector(".registre-corps")?.scrollTop || 0;
  const top = same ? main.scrollTop : 0;
  lastHash = location.hash;

  const section = page === "familles" ? "familles" : page === "histoires" ? "histoires" : "journee";
  main.replaceChildren(section === "familles" ? viewFamilies() : section === "histoires" ? viewStories() : viewDay(page, a, b));
  panes.forEach((sel, i) => { const node = main.querySelector(sel); if (node) node.scrollTop = scroll[i]; });
  const list = main.querySelector(".registre-corps");
  if (list) list.scrollTop = listScroll;
  main.scrollTop = top;

  renderNav(section);
  const title = { journee: "Ma journée", familles: "Familles", histoires: "Histoires" }[section];
  document.getElementById("titre").textContent = title;
  document.getElementById("sous-titre").textContent = date(data.today, { weekday: "long", day: "numeric", month: "long" });
  document.title = `Historia, ${title.toLocaleLowerCase("fr")}`;
}

function connection(ok) {
  const state = document.getElementById("etat");
  state.classList.toggle("panne", !ok);
  state.replaceChildren(ic(ok ? "arrows-clockwise" : "warning"),
    ok ? `Actualisé à ${new Date().toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" })}`
      : "Serveur injoignable, relancez python backoffice/server.py");
}

async function refresh(force) {
  try {
    const changed = await load();
    connection(true);
    // Ne pas effacer une saisie en cours quand une génération arrive.
    const typing = main.querySelector("textarea")?.value || document.activeElement?.matches("input, textarea");
    if (force || (changed && !typing)) render();
    else if (changed) raw = "";
  } catch (error) {
    connection(false);
  }
}

function setMenu(open) {
  nav.classList.toggle("ouverte", open);
  voile.hidden = !open;
  menuButton.setAttribute("aria-expanded", String(open));
}
menuButton.append(ic("list"));
menuButton.addEventListener("click", () => setMenu(!nav.classList.contains("ouverte")));
voile.addEventListener("click", () => setMenu(false));
addEventListener("keydown", (event) => { if (event.key === "Escape") setMenu(false); });
// Le lien d'évitement ne doit pas changer la route.
document.getElementById("evitement").addEventListener("click", (event) => { event.preventDefault(); main.focus(); });

addEventListener("hashchange", () => { say(""); setMenu(false); refresh(true); });
setInterval(() => refresh(false), 5000);
refresh(true);
