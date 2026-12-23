// NutriPredict — interface sans framework ni dépendance (module ES servi par FastAPI).
// Sécurité : aucune donnée n'est insérée en HTML brut (textContent uniquement), CSP stricte côté serveur.
// Jetons : accès en mémoire, renouvellement en sessionStorage (effacé à la fermeture de l'onglet),
// renouvelé automatiquement sur une réponse 401.

const $ = (selector, root = document) => root.querySelector(selector);
const fmt = (value, digits = 0) => value == null ? "—" : Number(value).toLocaleString("fr-FR", { maximumFractionDigits: digits, minimumFractionDigits: digits });
const state = { access: null, refresh: sessionStorage.getItem("np_refresh"), summary: null, view: "bilan", history: [], asking: false };

function h(tag, attrs = {}, ...children) {
  const el = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs)) {
    if (key === "class") el.className = value;
    else if (key.startsWith("on")) el.addEventListener(key.slice(2), value);
    else if (value !== false && value != null) el.setAttribute(key, value === true ? "" : value);
  }
  for (const child of children.flat()) if (child != null) el.append(child instanceof Node ? child : String(child));
  return el;
}

function toast(message, error = false) {
  const el = $("#toast");
  el.textContent = message;
  el.classList.add("show");
  el.classList.toggle("error", error);
  clearTimeout(toast.timer);
  // Une erreur reste plus longtemps : le temps de la lire.
  toast.timer = setTimeout(() => el.classList.remove("show"), error ? 8000 : 2600);
}

// ------------------------------------------------------------------ API

class ApiError extends Error {
  constructor(status, detail, fields = []) { super(detail); this.status = status; this.fields = fields; }
}

const sentence = (text) => text.charAt(0).toUpperCase() + text.slice(1) + (/[.!?]$/.test(text) ? "" : ".");

function errorText(payload, status) {
  if (status === 429) return "Trop de tentatives. Patientez une minute avant de réessayer.";
  const detail = payload && payload.detail;
  if (Array.isArray(detail)) return detail.map((d) => sentence(d.msg.replace(/^Value error, /, ""))).join(" ");
  return sentence(detail || `Erreur ${status}`);
}

async function api(path, { method = "GET", body, retry = true } = {}) {
  const headers = { "Content-Type": "application/json" };
  if (state.access) headers.Authorization = `Bearer ${state.access}`;
  let response;
  try {
    response = await fetch(path, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) });
  } catch {   // serveur arrêté ou réseau coupé : le navigateur dit « Failed to fetch »
    throw new ApiError(0, "L'application ne répond pas. Vérifiez qu'elle est lancée, puis réessayez.");
  }
  if (response.status === 401 && retry && state.refresh && !path.startsWith("/api/v1/auth/")) {
    if (await refreshTokens()) return api(path, { method, body, retry: false });
    endSession("Votre session a expiré. Reconnectez-vous.", true);
  }
  if (response.status === 204) return null;
  const payload = await response.json().catch(() => null);
  if (!response.ok) {
    // Erreur 422 : le dernier élément de « loc » est le nom du champ refusé.
    const fields = Array.isArray(payload?.detail) ? payload.detail.map((d) => d.loc?.at(-1)) : [];
    throw new ApiError(response.status, errorText(payload, response.status), fields);
  }
  return payload;
}

// Une erreur non traitée sur place (chargement d'une vue, ajout, suppression, export) s'affiche au lieu d'être avalée.
window.addEventListener("unhandledrejection", (event) => {
  const known = event.reason instanceof ApiError;
  if (known) event.preventDefault();   // dite à l'écran ; seules les vraies erreurs de code vont dans la console
  toast(known ? event.reason.message : "Une erreur est survenue. Réessayez dans un instant.", true);
});

// Erreur d'un formulaire (WCAG 3.3.1) : le message va dans .form-error, que les champs citent par aria-describedby ;
// aria-invalid marque les champs que le serveur désigne, à défaut le premier, et le focus y revient.
function formError(form, error) {
  $(".form-error", form).textContent = error ? error.message : "";
  const fields = [...form.querySelectorAll("[aria-describedby]")];
  const invalid = error ? fields.filter((field) => error.fields?.includes(field.name)) : [];
  if (error && !invalid.length) invalid.push(fields[0]);
  for (const field of fields) {
    if (invalid.includes(field)) field.setAttribute("aria-invalid", "true");
    else field.removeAttribute("aria-invalid");
  }
  if (error) invalid[0].focus();
}

function storeTokens(tokens) {
  state.access = tokens.access_token;
  state.refresh = tokens.refresh_token;
  sessionStorage.setItem("np_refresh", tokens.refresh_token);
}

// Un seul renouvellement à la fois : deux appels lancés ensemble (le Journal en fait deux) qui reçoivent 401 attendent
// le même. Sinon le second présente un jeton déjà échangé, le serveur y voit un vol et révoque toutes les sessions.
let refreshing = null;
function refreshTokens() {
  refreshing ??= (async () => {
    try {
      storeTokens(await api("/api/v1/auth/refresh", { method: "POST", body: { refresh_token: state.refresh }, retry: false }));
      return true;
    } catch (error) {
      if (error.status !== 401) throw error;   // service arrêté ou trop sollicité : la session reste valable
      return false;
    } finally {
      refreshing = null;
    }
  })();
  return refreshing;
}

// Fin de session : la page est rechargée, pour que rien du compte (conversation, bilan, journal) ne reste à l'écran ni
// ne parte avec la première question du compte suivant. Les formulaires sont vidés avant : Firefox garde leur contenu
// d'un chargement à l'autre. Le message est affiché après le rechargement.
function endSession(notice = "", expired = false) {
  sessionStorage.removeItem("np_refresh");
  sessionStorage.setItem(expired ? "np_expired" : "np_notice", notice);
  for (const form of document.forms) form.reset();
  if (!expired) history.replaceState(null, "", location.pathname);   // le compte suivant commence au bilan
  location.reload();
}

// ------------------------------------------------------------------ Graphiques SVG

const SVG = "http://www.w3.org/2000/svg";
function s(tag, attrs = {}) {
  const el = document.createElementNS(SVG, tag);
  for (const [key, value] of Object.entries(attrs)) el.setAttribute(key, value);
  return el;
}

function scale([d0, d1], [r0, r1]) {
  const span = d1 - d0 || 1;
  return (v) => r0 + ((v - d0) / span) * (r1 - r0);
}

function niceTicks(min, max, count = 5) {
  const step = Math.pow(10, Math.floor(Math.log10((max - min) / count || 1)));
  const err = ((max - min) / count) / step;
  const nice = (err >= 5 ? 10 : err >= 2 ? 5 : err >= 1 ? 2 : 1) * step;
  const ticks = [];
  for (let v = Math.ceil(min / nice) * nice; v <= max + 1e-9; v += nice) ticks.push(Number(v.toFixed(6)));
  return ticks;
}

function pathFrom(points, x, y) {
  return points.map((p, i) => `${i ? "L" : "M"}${x(p[0]).toFixed(1)},${y(p[1]).toFixed(1)}`).join("");
}

/**
 * Graphique de séries temporelles. series : [{points: [[x, y]], kind: "trend"|"theory"|"alt"|"raw", label}]
 * band : [[x, low, high]] ; target : valeur horizontale ; xLabel : fonction de format de l'axe x.
 */
function lineChart(svg, { series, band, target, xLabel, yUnit, height = 300, animate = false }) {
  svg.replaceChildren();
  // Le repère suit la largeur réelle : le texte garde sa taille lisible sur téléphone.
  const width = Math.max(300, Math.round(svg.getBoundingClientRect().width) || 640);
  if (width < 500) height = Math.round(height * 0.85);
  svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
  const m = { top: 16, right: 92, bottom: 30, left: 52 };
  const xs = series.flatMap((serie) => serie.points.map((p) => p[0])).concat((band || []).map((b) => b[0]));
  const ys = series.flatMap((serie) => serie.points.map((p) => p[1])).concat((band || []).flatMap((b) => [b[1], b[2]]));
  if (target != null) ys.push(target);
  const pad = (Math.max(...ys) - Math.min(...ys)) * 0.08 || 1;
  const yDomain = [Math.min(...ys) - pad, Math.max(...ys) + pad];
  const x = scale([Math.min(...xs), Math.max(...xs)], [m.left, width - m.right]);
  const y = scale(yDomain, [height - m.bottom, m.top]);

  const grid = s("g", { class: "grid" });
  const axis = s("g", { class: "axis" });
  for (const tick of niceTicks(...yDomain)) {
    grid.append(s("line", { x1: m.left, x2: width - m.right, y1: y(tick), y2: y(tick) }));
    const label = s("text", { x: m.left - 8, y: y(tick) + 4, "text-anchor": "end" });
    label.textContent = `${fmt(tick, tick % 1 ? 1 : 0)}${yUnit ? " " + yUnit : ""}`;
    axis.append(label);
  }
  const [xMin, xMax] = [Math.min(...xs), Math.max(...xs)];
  const steps = Math.min(width < 500 ? 2 : 4, Math.max(1, Math.round(xMax - xMin)));   // jamais deux fois la même date
  for (let i = 0; i <= steps; i++) {
    const value = xMin + ((xMax - xMin) * i) / steps;
    const label = s("text", { x: x(value), y: height - 8, "text-anchor": i === 0 ? "start" : i === steps ? "end" : "middle" });
    label.textContent = xLabel(value);
    axis.append(label);
  }
  svg.append(grid, axis);

  if (band && band.length) {
    const upper = band.map((b) => [b[0], b[2]]);
    const lower = band.map((b) => [b[0], b[1]]).reverse();
    svg.append(s("path", { class: "series-band", d: pathFrom(upper, x, y) + pathFrom(lower, x, y).replace("M", "L") + "Z" }));
  }
  if (target != null) {
    svg.append(s("line", { class: "series-target", x1: m.left, x2: width - m.right, y1: y(target), y2: y(target) }));
    const label = s("text", { class: "series-label", x: width - m.right + 6, y: y(target) + 4 });
    label.textContent = "objectif";
    svg.append(label);
  }
  for (const serie of series) {
    if (serie.kind === "raw") {
      for (const p of serie.points) svg.append(s("circle", { class: "series-raw", cx: x(p[0]), cy: y(p[1]), r: 2.6 }));
      continue;
    }
    const path = s("path", { class: `series-${serie.kind}`, d: pathFrom(serie.points, x, y) });
    svg.append(path);
    if (animate && serie.kind === "trend") {
      const length = path.getTotalLength();
      path.style.setProperty("--len", length);
      path.classList.add("draw");
    }
    if (serie.label) {
      const last = serie.points[serie.points.length - 1];
      const label = s("text", { class: `series-label ${serie.kind === "trend" ? "accent" : ""}`, x: x(last[0]) + 6, y: y(last[1]) + 4 });
      label.textContent = serie.label;
      svg.append(label);
    }
  }
  // Deux courbes qui finissent au même endroit : leurs noms s'écartent au lieu de se superposer.
  const names = [...svg.querySelectorAll(".series-label")].sort((a, b) => a.getAttribute("y") - b.getAttribute("y"));
  names.forEach((name, i) => {
    if (i) name.setAttribute("y", Math.max(Number(name.getAttribute("y")), Number(names[i - 1].getAttribute("y")) + 15));
  });
}

function barChart(svg, rows, unit) {
  svg.replaceChildren();
  const width = 420, rowHeight = 42, height = rows.length * rowHeight + 10, left = 140;
  svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
  svg.setAttribute("aria-label", rows.map((r) => `${r.label} : ${fmt(r.value, 2)} ${unit}`).join(", "));
  const max = Math.max(...rows.map((r) => r.value));
  const x = scale([0, max * 1.15], [left, width - 10]);
  rows.forEach((row, i) => {
    const top = i * rowHeight + 8;
    const name = s("text", { class: "series-label", x: 0, y: top + 20 });
    name.textContent = row.label;
    const bar = s("rect", { class: row.accent ? "bar-model" : "bar-ref", x: left, y: top + 4, height: 24, width: x(row.value) - left, rx: 4 });
    const value = s("text", { class: "series-label", x: x(row.value) + 8, y: top + 21 });
    value.textContent = `${fmt(row.value, 2)} ${unit}`;
    svg.append(name, bar, value);
  });
}

// ------------------------------------------------------------------ Navigation

const VIEWS = ["bilan", "journal", "coach", "modele", "compte"];

function showAuth() {
  $("#app-view").hidden = true;
  $("#auth-view").hidden = false;
  $("#login-email").focus();
}

function showApp() {
  $("#auth-view").hidden = true;
  $("#app-view").hidden = false;
  route();
}

function route() {
  const view = VIEWS.includes(location.hash.slice(1)) ? location.hash.slice(1) : "bilan";
  state.view = view;
  for (const name of VIEWS) $(`#view-${name}`).hidden = name !== view;
  for (const link of document.querySelectorAll(".tabs a")) {
    if (link.dataset.view === view) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  const title = $(`#view-${view} h1`);
  document.title = `${title.textContent} — NutriPredict`;
  (view === "coach" ? $("#chat-input") : title).focus();
  ({ bilan: loadSummary, journal: loadJournal, coach: () => {}, modele: loadModel, compte: loadAccount })[view]();
}

// Le lien d'évitement mène au titre de la vue affichée sans toucher au hash : « #main » relançait route() vers le bilan.
$(".skip").addEventListener("click", (event) => {
  event.preventDefault();
  ($("#app-view").hidden ? $("#auth-title") : $(`#view-${state.view} h1`)).focus();
});

// ------------------------------------------------------------------ Bilan

async function loadSummary() {
  try {
    state.summary = await api("/api/v1/coach/summary");
  } catch (error) {
    if (error.status !== 409) throw error;
    // Demandé avant d'afficher quoi que ce soit : un formulaire vide montré à tort effacerait les antécédents enregistrés.
    const profile = await api("/api/v1/me/profile").catch((e) => { if (e.status !== 404) throw e; });
    if (state.view !== "bilan") return;   // Mon compte s'est ouvert entre-temps : le formulaire y reste
    $("#bilan-content").hidden = true;
    $("#bilan-empty").hidden = false;
    $("#bilan-empty").append($("#profile-form"));
    $("#profile-form").hidden = Boolean(profile);
    $("#to-journal").hidden = !profile;
    if (profile) {
      $("#bilan-empty h2").textContent = "Étape 2 sur 2 : votre poids du jour";
      $("#bilan-empty p").textContent = "Votre profil est enregistré. Il ne manque qu'une pesée récente pour afficher le bilan.";
    }
    return;
  }
  $("#bilan-empty").hidden = true;
  $("#bilan-content").hidden = false;
  renderSummary(state.summary);
}

function renderSummary(sum) {
  const d = sum.depense;
  $("#expenditure-label").textContent = d.fiable ? "Votre dépense réelle" : "Votre dépense estimée";
  $("#expenditure-value").textContent = fmt(d.retenue);
  const detail = $("#expenditure-detail");
  detail.replaceChildren();
  const noted = sum.historique.slice(-29, -1).filter((p) => p.apport != null).length;
  const guided = !sum.profil.antecedents.includes("tca");   // aucune consigne de contrôle quotidien après un tel antécédent
  if (d.fiable) {
    detail.append("La formule annonçait ", h("s", {}, `${fmt(d.theorique)} kcal`), `. Mesurée sur ${d.pesees} pesées en ${d.jours} jours, à ± ${fmt((d.haute - d.basse) / 2)} kcal près si tous vos repas sont notés.`);
  } else {
    detail.append(`Calculée par la formule de Mifflin-St Jeor. La mesure tirée de vos pesées et de vos repas est encore à ± ${fmt((d.haute - d.basse) / 2)} kcal près ; sous ± 300 kcal, elle prendra le relais.`);
    if (guided && sum.historique.length > 28 && noted < 24) detail.append(` Vos repas sont notés ${noted} jours sur les 28 derniers : il en faut presque tous.`);
  }

  const o = sum.objectif_calorique;
  $("#fact-target").textContent = `${fmt(o.kcal)} kcal`;
  $("#fact-target-detail").textContent = o.ecart_kcal ? `${o.ecart_kcal > 0 ? "+" : ""}${fmt(o.ecart_kcal)} kcal par rapport à la dépense` : "équilibre";
  const fat = sum.masse_grasse;
  $("#fact-fat").textContent = fat ? `${fmt(fat.body_fat_pct, 1)} %` : "—";
  $("#fact-fat-detail").textContent = fat ? `entre ${fmt(fat.low, 1)} et ${fmt(fat.high, 1)} %` : "ajoutez un tour de taille";
  const t = sum.tendance;
  $("#fact-trend").textContent = `${fmt(t.poids_tendance_kg, 1)} kg`;
  $("#fact-trend-detail").textContent = t.variation_7j_kg == null ? `IMC ${fmt(sum.profil.imc, 1)}` : `${t.variation_7j_kg > 0 ? "+" : ""}${fmt(t.variation_7j_kg, 2)} kg en 7 jours`;
  const in90 = sum.prevision.find((p) => p.jour >= 91) || sum.prevision[sum.prevision.length - 1];
  $("#fact-forecast").textContent = `${fmt(in90.hall, 1)} kg`;
  $("#fact-forecast-detail").textContent = t.jours_avant_objectif ? `objectif atteint dans ${t.jours_avant_objectif} jours environ` : "selon le modèle de Hall";

  $("#warnings").replaceChildren(...sum.avertissements.map((w) => h("li", {}, w)));

  const start = new Date(`${sum.historique[0].jour}T12:00`);   // sans heure, une date est lue en UTC : la veille aux Antilles
  const dayLabel = (i) => new Date(start.getTime() + i * 864e5).toLocaleDateString("fr-FR", { day: "numeric", month: "short" });
  const hist = sum.historique.map((p, i) => ({ ...p, i }));
  const weighed = hist.filter((p) => p.poids != null);
  const starting = hist.length < 7 || weighed.length < 2;   // trop tôt pour une courbe : les étapes à suivre à la place
  $("#first-days").hidden = !starting || !guided;
  $(".hero-chart").hidden = starting;
  if (!starting) lineChart($("#chart-expenditure"), {
    band: hist.map((p) => [p.i, p.depense - 1.96 * p.depense_sd, p.depense + 1.96 * p.depense_sd]),
    series: [
      { kind: "theory", points: [[0, d.theorique], [hist.length - 1, d.theorique]], label: "formule" },
      { kind: "trend", points: hist.map((p) => [p.i, p.depense]), label: "vos pesées" },
    ],
    xLabel: dayLabel, yUnit: "", animate: true,
  });
  $("#chart-expenditure").setAttribute("aria-label", `Dépense estimée : ${fmt(d.theorique)} kcal par la formule, ${fmt(d.adaptative)} kcal d'après les pesées.`);

  $("#weight-later").hidden = weighed.length > 1;
  $("#weight-figure").classList.toggle("waiting", weighed.length < 2);
  if (weighed.length > 1) lineChart($("#chart-weight"), {
    series: [
      { kind: "raw", points: weighed.map((p) => [p.i, p.poids]) },
      { kind: "trend", points: hist.map((p) => [p.i, p.tendance]), label: "tendance" },
    ],
    target: sum.profil.poids_cible_kg, xLabel: dayLabel, yUnit: "kg", height: 280,
  });
  $("#chart-weight").setAttribute("aria-label", `${weighed.length} pesées en ${hist.length} jours : poids tendance de ${fmt(hist[0].tendance, 1)} kg au début, ${fmt(t.poids_tendance_kg, 1)} kg aujourd'hui.`);
  $("#weight-body").replaceChildren(...weighed.slice(-14).reverse().map((p) => h("tr", {},
    h("td", {}, dayLabel(p.i)), h("td", {}, `${fmt(p.poids, 1)} kg`), h("td", {}, `${fmt(p.tendance, 1)} kg`))));
  lineChart($("#chart-forecast"), {
    series: [
      { kind: "alt", points: sum.prevision.map((p) => [p.jour, p.regle_7700]), label: "7 700 kcal" },
      { kind: "trend", points: sum.prevision.map((p) => [p.jour, p.hall]), label: "Hall" },
    ],
    target: sum.profil.poids_cible_kg, xLabel: (v) => (v ? `${Math.round(v / 7)} sem.` : "aujourd'hui"), yUnit: "kg", height: 280,
  });
  $("#chart-forecast").setAttribute("aria-label", `Dans trois mois : ${fmt(in90.hall, 1)} kg selon le modèle de Hall, ${fmt(in90.regle_7700, 1)} kg selon la règle des 7 700 kcal.`);
  // Une ligne toutes les 4 semaines (prévision hebdomadaire), plus la dernière.
  const last = sum.prevision.length - 1;
  $("#forecast-body").replaceChildren(...sum.prevision.filter((p, i) => i % 4 === 0 || i === last).map((p) => h("tr", {},
    h("td", {}, p.jour ? `dans ${Math.round(p.jour / 7)} semaines` : "aujourd'hui"), h("td", {}, `${fmt(p.hall, 1)} kg`), h("td", {}, `${fmt(p.regle_7700, 1)} kg`))));
}

$("#profile-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  const data = Object.fromEntries(new FormData(form));
  const conditions = [...form.querySelectorAll("input[name=conditions]:checked")].map((box) => box.value);
  const body = { sex: data.sex, birth_year: Number(data.birth_year), height_cm: Number(data.height_cm), activity: data.activity,
                 goal: data.goal, target_weight_kg: data.target_weight_kg ? Number(data.target_weight_kg) : null, conditions };
  try {
    await api("/api/v1/me/profile", { method: "PUT", body });
    formError(form, null);
    state.summary = null;
    toast("Profil enregistré");
    if (state.view !== "compte") {
      const measures = await api("/api/v1/me/measurements?days=730");
      if (measures.length) route(); else location.hash = "#journal";
    }
  } catch (error) { formError(form, error); }
});

async function loadAccount() {
  // Le même formulaire sert à la création (bilan vide) et à la modification (Mon compte).
  // Caché jusqu'à la réponse : enregistré vide, il effacerait les antécédents.
  const form = $("#profile-form");
  $("#profile-slot").hidden = true;
  $("#profile-slot").append(form);
  form.hidden = false;
  $("#account-email").textContent = `Connecté avec ${(await api("/api/v1/me")).email}`;
  try {
    const profile = await api("/api/v1/me/profile");
    form.querySelector(`input[name=sex][value=${profile.sex}]`).checked = true;
    for (const name of ["birth_year", "height_cm", "activity", "goal"]) form[name].value = profile[name];
    form.target_weight_kg.value = profile.target_weight_kg ?? "";
    for (const box of form.querySelectorAll("input[name=conditions]")) box.checked = profile.conditions.includes(box.value);
  } catch (error) { if (error.status !== 404) throw error; }
  $("#profile-slot").hidden = false;
}

// ------------------------------------------------------------------ Journal

const today = () => new Date(Date.now() - new Date().getTimezoneOffset() * 6e4).toISOString().slice(0, 10);

// Une saisie commencée n'est jamais remplacée par la réponse du serveur, qui arrive parfois après elle.
const typed = new Set();
$("#weight-form").addEventListener("input", (event) => typed.add(event.target.name));
let journalTurn = 0;

// Onglet resté ouvert depuis la veille : le Journal suivait « aujourd'hui », il doit suivre encore. Sinon la pesée du
// matin remplacerait celle d'hier.
const dayIsOver = () => { const { value, max } = $("#journal-day"); return max && value === max && max !== today(); };

// Rien d'un jour ne reste sous la date d'un autre, même si la suite tarde ou échoue : ni saisie, ni pesée, ni repas.
function clearDay() {
  typed.clear();
  state.loaded = null;
  $("#weight-form").reset();
  formError($("#weight-form"), null);
  $("#meals-body").replaceChildren();
  for (const total of ["kcal", "p", "c", "f"]) $(`#total-${total}`).textContent = "";
  $("#meals-target").textContent = "";
}

async function loadJournal() {
  const turn = ++journalTurn;
  const dayInput = $("#journal-day");
  if (dayIsOver()) { clearDay(); dayInput.value = today(); }
  // max n'est pas imposé hors d'un formulaire : une date saisie au clavier peut le dépasser.
  dayInput.max = today();
  if (dayInput.value > dayInput.max) toast("Le journal ne peut pas être dans le futur : retour à aujourd'hui.", true);
  if (!dayInput.value || dayInput.value > dayInput.max) dayInput.value = today();
  const day = dayInput.value;
  const [meals, measures] = await Promise.all([
    api(`/api/v1/me/meals?day=${encodeURIComponent(day)}`),
    api("/api/v1/me/measurements?days=730"),
    // L'objectif du jour vient du bilan, redemandé après une pesée. S'il manque, le Journal s'affiche quand même.
    state.summary || api("/api/v1/coach/summary").then((sum) => { state.summary = sum; }).catch(() => {}),
  ]);
  if (turn !== journalTurn) return;   // le jour a changé entre-temps : une réponse plus récente arrive
  state.loaded = day;
  state.weighed = measures.length > 0;
  const measure = measures.find((m) => m.day === day);
  const form = $("#weight-form");
  if (!typed.has("weight_kg")) form.weight_kg.value = measure ? measure.weight_kg : "";
  if (!typed.has("waist_cm")) form.waist_cm.value = measure && measure.waist_cm ? measure.waist_cm : "";
  $("#weight-form button").textContent = measure ? "Mettre à jour la pesée" : "Enregistrer la pesée";

  const total = { kcal: 0, p: 0, c: 0, f: 0 };
  $("#meals-body").replaceChildren(...meals.map((meal, index) => {
    total.kcal += meal.kcal; total.p += meal.protein_g; total.c += meal.carbs_g; total.f += meal.fat_g;
    return h("tr", {},
      h("td", {}, meal.label), h("td", {}, `${fmt(meal.quantity_g)} g`), h("td", {}, `${fmt(meal.kcal)} kcal`),
      h("td", {}, `${fmt(meal.protein_g, 1)} g`), h("td", {}, `${fmt(meal.carbs_g, 1)} g`), h("td", {}, `${fmt(meal.fat_g, 1)} g`),
      h("td", {}, h("button", { type: "button", "aria-label": `Retirer ${meal.label}`, onclick: () => removeMeal(meal.id, index) }, "Retirer")));
  }));
  if (!meals.length) $("#meals-body").append(h("tr", {}, h("td", { colspan: 7 }, "Aucun aliment consigné ce jour-là. Recherchez un aliment pour commencer.")));
  $("#total-kcal").textContent = `${fmt(total.kcal)} kcal`;
  $("#total-p").textContent = `${fmt(total.p, 1)} g`;
  $("#total-c").textContent = `${fmt(total.c, 1)} g`;
  $("#total-f").textContent = `${fmt(total.f, 1)} g`;
  const target = state.summary && state.summary.objectif_calorique.kcal;
  $("#meals-target").textContent = target ? `Objectif du jour : ${fmt(target)} kcal, reste ${fmt(Math.max(0, target - total.kcal))} kcal.` : "";
}

async function removeMeal(id, index) {
  await api(`/api/v1/me/meals/${id}`, { method: "DELETE" });
  toast("Aliment retiré");
  await loadJournal();
  // Le bouton actionné a disparu : le focus passe au « Retirer » de même rang, sinon à la recherche d'aliment.
  const buttons = document.querySelectorAll("#meals-body button");
  (buttons[Math.min(index, buttons.length - 1)] || $("#food-query")).focus();
}

$("#journal-day").addEventListener("change", () => { clearDay(); loadJournal(); });
const followTheDay = () => { if (!document.hidden && state.access && state.view === "journal" && dayIsOver()) loadJournal(); };
for (const event of ["visibilitychange", "focusin", "keydown"]) document.addEventListener(event, followTheDay);

$("#weight-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  const day = $("#journal-day").value;
  if (state.weighing === day) return;   // double clic : une seule pesée part
  state.weighing = day;
  const sent = [...new FormData(form)];
  const body = { day, weight_kg: Number(form.weight_kg.value), waist_cm: form.waist_cm.value ? Number(form.waist_cm.value) : null };
  const sameDay = () => state.view === "journal" && $("#journal-day").value === day;
  try {
    // Jour pas encore lu : le champ vide ne dit pas que le tour de taille manque, et l'envoyer ainsi l'effacerait.
    if (state.loaded !== day && !typed.has("waist_cm")) {
      body.waist_cm = (await api("/api/v1/me/measurements?days=730")).find((m) => m.day === day)?.waist_cm ?? null;
    }
    await api("/api/v1/me/measurements", { method: "POST", body });
    if (sameDay()) {
      formError(form, null);
      for (const [name, value] of sent) if (form[name].value === value) typed.delete(name);   // pas ce qui a été tapé depuis
    }
    state.summary = null;
    toast("Pesée enregistrée");
    if (state.view === "bilan") loadSummary();
    else if (state.view === "journal" && state.weighed === false) location.hash = "#bilan";   // la première : le bilan, ou le profil s'il manque
    else if (state.view === "journal") loadJournal();
  } catch (error) {
    if (sameDay()) formError(form, error);
    else toast(`Pesée du ${new Date(`${day}T12:00`).toLocaleDateString("fr-FR", { day: "numeric", month: "long" })} non enregistrée. ${error.message}`, true);
  } finally { if (state.weighing === day) state.weighing = null; }
});

function renderFoods(foods) {
  const list = $("#food-results");
  if (!foods.length) { list.replaceChildren(h("li", {}, "Aucun aliment trouvé. Essayez un mot plus simple.")); return; }
  list.replaceChildren(...foods.map((food) => {
    const form = h("form", {},
      h("label", { class: "visually-hidden", for: `qty-${food.id}` }, `Quantité en grammes pour ${food.name}`),
      h("input", { id: `qty-${food.id}`, type: "number", min: 1, max: 3000, value: 100, required: true }),
      h("span", { class: "hint" }, "g"),
      h("button", { type: "submit", "aria-label": `Ajouter ${food.name}` }, "Ajouter"));
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (form.sending) return;   // double clic : un seul aliment
      form.sending = true;
      try {
        await api("/api/v1/me/meals", { method: "POST", body: { day: $("#journal-day").value, food_id: food.id, quantity_g: Number($("input", form).value) } });
      } finally { form.sending = false; }
      toast(`${food.name} ajouté`);
      loadJournal();
    });
    return h("li", {},
      h("span", { class: "food-name" }, food.name, food.nutriscore ? h("span", { class: `nutriscore ns-${food.nutriscore}`, title: `Nutri-Score ${food.nutriscore}` }, food.nutriscore) : null),
      h("span", { class: "food-meta" }, `${fmt(food.kcal)} kcal, protéines ${fmt(food.protein_g, 1)} g, glucides ${fmt(food.carbs_g, 1)} g, lipides ${fmt(food.fat_g, 1)} g pour 100 g${food.brand ? ", " + food.brand : ""} (${food.source === "ciqual" ? "Ciqual" : "Open Food Facts"})`),
      form);
  }));
}

// La dernière recherche gagne : un code-barres peut répondre plusieurs secondes après elle.
let foodTurn = 0;
async function findFoods(path) {
  const turn = ++foodTurn;
  const found = await api(path).then((foods) => [foods].flat(), (error) => error);
  if (turn !== foodTurn) return;
  if (Array.isArray(found)) renderFoods(found);
  else $("#food-results").replaceChildren(h("li", {}, found.message));
}

$("#food-search-form").addEventListener("submit", (event) => {
  event.preventDefault();
  const q = $("#food-query").value.trim();
  if (q.length >= 2) findFoods(`/api/v1/foods/search?q=${encodeURIComponent(q)}&limit=12`);
});

$("#barcode-form").addEventListener("submit", (event) => {
  event.preventDefault();
  findFoods(`/api/v1/foods/barcode/${encodeURIComponent($("#barcode").value.trim())}`);
});

// ------------------------------------------------------------------ Coach

function addMessage(role, text, meta) {
  const item = h("li", { class: role === "user" ? "from-user" : "from-coach" }, text);
  if (meta) item.append(meta);
  $("#chat-log").append(item);
  item.scrollIntoView({ block: "nearest", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
  return item;
}

// Mise en forme minimale des réponses (gras, paragraphes, listes) avec des nœuds DOM, jamais innerHTML :
// un modèle local écrit en Markdown, et un texte venu d'un LLM ne doit jamais être interprété comme du HTML.
function formatAnswer(text) {
  const inline = (s) => s.split(/\*\*(.+?)\*\*/g).map((part, i) => (i % 2 ? h("strong", {}, part) : part));
  const blocks = [];
  let list = null;
  for (const raw of text.trim().split("\n")) {
    const line = raw.trim();
    const bullet = line.match(/^[-*•]\s+(.*)/);
    if (bullet) {
      if (!list) blocks.push((list = h("ul", {})));
      list.append(h("li", {}, inline(bullet[1])));
    } else {
      list = null;
      if (line) blocks.push(h("p", {}, inline(line)));
    }
  }
  return blocks;
}

async function ask(question) {
  if (state.asking) return;
  state.asking = true;
  // aria-disabled plutôt que disabled : le bouton actionné garde le focus pendant l'envoi.
  const buttons = document.querySelectorAll("#chat-form button, #suggestions button");
  for (const button of buttons) button.setAttribute("aria-disabled", "true");
  addMessage("user", question);
  const pending = addMessage("coach", "Le coach consulte vos données…");
  pending.classList.add("pending");
  try {
    const reply = await api("/api/v1/chat", { method: "POST", body: { message: question, history: state.history.slice(-6) } });
    const modes = { llm: `IA générative (${reply.modele})`, secours: "réponse calculée sans IA générative", "garde-fou": "garde-fou santé" };
    const meta = h("span", { class: "meta" },
      h("span", { class: `mode mode-${reply.mode}` }, modes[reply.mode] || reply.mode),
      reply.sources.length ? [". Sources : ", ...reply.sources.flatMap((src, i) => [i ? ", " : "", h("a", { href: `${src.url}#page=${src.page}`, target: "_blank", rel: "noopener" }, `Santé publique France, p. ${src.page}`)])] : null,
      reply.note ? h("span", { class: "meta" }, reply.note) : null,
      h("span", { class: "meta" }, reply.disclaimer));
    pending.replaceChildren(...formatAnswer(reply.answer), meta);
    state.history.push({ role: "user", content: question }, { role: "assistant", content: reply.answer.slice(0, 2000) });   // limite de l'API
  } catch (error) {
    pending.textContent = error.message;
    // Rien à retaper, sauf en fin de session : Firefox garderait la question pour le compte suivant.
    if (error.status !== 401 && !$("#chat-input").value) $("#chat-input").value = question;
  } finally {
    pending.classList.remove("pending");
    state.asking = false;
    for (const button of buttons) button.removeAttribute("aria-disabled");
  }
}

$("#chat-form").addEventListener("submit", (event) => {
  event.preventDefault();
  const input = $("#chat-input");
  const question = input.value.trim();
  if (!question || state.asking) return;
  input.value = "";
  ask(question);
});
$("#chat-input").addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); $("#chat-form").requestSubmit(); }
});
for (const button of document.querySelectorAll("#suggestions button")) button.addEventListener("click", () => ask(button.textContent));

// ------------------------------------------------------------------ Modèle

async function loadModel() {
  const card = await api("/api/v1/coach/model-card");
  const t = card.test;
  $("#model-version").textContent = `Version ${card.version}, entraînée le ${new Date(card.entraine_le).toLocaleDateString("fr-FR")}`;
  $("#model-summary").textContent = `Entraîné sur ${fmt(card.donnees.n_entrainement)} adultes de l'enquête américaine NHANES dont la masse grasse a été mesurée par absorptiométrie (DXA), puis testé sur ${fmt(card.donnees.n_test)} autres personnes jamais vues. Il se trompe en moyenne de ${fmt(t.modele.mae, 2)} points, contre ${fmt(t.rfm.mae, 2)} pour la formule scientifique RFM : ${fmt(card.gain_vs_rfm * 100)} % d'erreur en moins. Son intervalle à 90 % contient la vraie valeur dans ${fmt(card.couverture_test * 100)} % des cas.`;
  barChart($("#chart-mae"), [
    { label: "Modèle NutriPredict", value: t.modele.mae, accent: true },
    { label: "Formule RFM (2018)", value: t.rfm.mae },
    { label: "Formule Deurenberg", value: t.deurenberg.mae },
  ], "pts");
  const groups = { sexe: "Sexe", tranche_age: "Âge", classe_imc: "IMC", origine: "Origine" };
  const order = Object.keys(groups);
  const rows = [...card.equite].sort((a, b) => order.indexOf(a.groupe) - order.indexOf(b.groupe) || a.valeur.localeCompare(b.valeur, "fr", { numeric: true }));
  $("#fairness-body").replaceChildren(...rows.map((row) => h("tr", {},
    h("td", {}, `${groups[row.groupe]} : ${row.valeur === "F" ? "femmes" : row.valeur === "M" ? "hommes" : row.valeur}`),
    h("td", {}, fmt(row.n)),
    h("td", { class: row.mae_modele < row.mae_rfm ? "better" : "" }, fmt(row.mae_modele, 2)),
    h("td", {}, fmt(row.mae_rfm, 2)))));
  $("#model-limits").replaceChildren(...card.limites.map((l) => h("li", {}, l)));
}

// ------------------------------------------------------------------ Compte

$("#export-btn").addEventListener("click", async () => {
  const data = await api("/api/v1/me/export");
  const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }));
  h("a", { href: url, download: `nutripredict-mes-donnees-${today()}.json` }).click();
  URL.revokeObjectURL(url);
  toast("Données téléchargées");
});

$("#delete-btn").addEventListener("click", () => {
  $("#confirm-dialog").returnValue = "";   // Échap ne la change pas : sans cela, « confirm » d'un essai raté resterait
  $("#confirm-dialog").showModal();
});
$("#confirm-dialog").addEventListener("close", async () => {
  if ($("#confirm-dialog").returnValue !== "confirm") return;
  await api("/api/v1/me", { method: "DELETE" });
  endSession("Compte supprimé");
});

$("#logout-btn").addEventListener("click", async () => {
  await api("/api/v1/auth/logout", { method: "POST", body: { refresh_token: state.refresh } }).catch(() => {});
  endSession();
});

// ------------------------------------------------------------------ Authentification

function authHandler(path, toBody) {
  return async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    const button = $("button[type=submit]", form);
    button.disabled = true;
    try {
      storeTokens(await api(path, { method: "POST", body: toBody(form) }));
      form.reset();
      formError(form, null);
      showApp();
    } catch (error) {
      formError(form, error);
    } finally { button.disabled = false; }
  };
}

$("#login-form").addEventListener("submit", authHandler("/api/v1/auth/login", (f) => ({ email: f.email.value.trim(), password: f.password.value })));
$("#register-form").addEventListener("submit", authHandler("/api/v1/auth/register", (f) => ({ email: f.email.value.trim(), password: f.password.value, health_consent: f.health_consent.checked })));
$("#toggle-auth").addEventListener("click", () => {
  const register = $("#register-form");
  register.hidden = !register.hidden;
  $("#login-form").hidden = !register.hidden;
  $("#toggle-auth").textContent = register.hidden ? "Pas encore de compte ? Créer un compte" : "Déjà inscrit ? Se connecter";
  $(register.hidden ? "#login-email" : "#register-email").focus();
});

window.addEventListener("hashchange", () => { if (state.access) route(); });
// Un nouveau clic sur l'onglet affiché relance la vue : c'est le geste naturel après « réessayez ».
for (const link of document.querySelectorAll(".tabs a")) link.addEventListener("click", () => { if (link.hash === location.hash) route(); });

(async function start() {
  try {
    if (state.refresh && !(await refreshTokens())) return endSession("Votre session a expiré. Reconnectez-vous.", true);
  } catch (error) {
    showAuth();
    $("#login-error").textContent = `${error.message} Votre session est gardée : rechargez la page.`;
    return;
  }
  const [notice, expired] = ["np_notice", "np_expired"].map((key) => { const text = sessionStorage.getItem(key); sessionStorage.removeItem(key); return text; });
  if (state.access) showApp(); else showAuth();
  if (notice) toast(notice);
  if (expired) $("#login-error").textContent = expired;   // reste affiché, et le champ qui a le focus le cite
})();
