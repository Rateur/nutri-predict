// NutriPredict — site : apparitions, calculateur de la formule, nuage de points animé.
// La page est complète sans ce script ; il n'ajoute que le calcul en direct, les onglets et le mouvement.
document.documentElement.classList.add("js");

// Apparitions : chaque bloc monte une fois en entrant dans l'écran ; ceux qui entrent ensemble se suivent de près.
const seen = new IntersectionObserver((entries) => {
  let n = 0;
  for (const entry of entries) {
    if (!entry.isIntersecting) continue;
    entry.target.style.setProperty("--delay", `${n++ * 0.08}s`);
    entry.target.classList.add("in");
    seen.unobserve(entry.target);
  }
}, { rootMargin: "0px 0px -8% 0px" });
document.querySelectorAll("[data-reveal]").forEach((el) => seen.observe(el));

const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;

// Barre : l'arrêt jaune est la section à l'écran, ceux d'avant sont pleins ; sur téléphone, le bouton porte son nom.
const menu = document.getElementById("sommaire");
const toc = document.querySelector(".toc");
const stops = [...menu.querySelectorAll("ol a")].filter((a) => a.getAttribute("href").startsWith("#"));
if (stops.length) {
  const sections = stops.map((a) => document.querySelector(a.hash));
  let current = null;
  const mark = () => {
    const line = innerHeight * 0.4;
    const now = sections.findLastIndex((section) => section.getBoundingClientRect().top <= line);
    if (now === current) return;
    current = now;
    stops.forEach((a, i) => {
      a.classList.toggle("past", i < now);
      if (i === now) a.setAttribute("aria-current", "true"); else a.removeAttribute("aria-current");
    });
    toc.textContent = now < 0 ? toc.dataset.label : stops[now].textContent;
  };
  addEventListener("scroll", mark, { passive: true });
  addEventListener("resize", mark);
  mark();
}
menu.addEventListener("click", (event) => { if (event.target.closest("a") && menu.matches(":popover-open")) menu.hidePopover(); });

// Lecteur : à côté du PDF, un chapitre s'ouvre dans le cadre ; sinon (téléphone), dans le lecteur de l'appareil.
const reader = document.querySelector(".reader iframe");
if (reader && navigator.pdfViewerEnabled) {
  const chapters = document.querySelectorAll(".reader-side li a");
  const wide = matchMedia("(min-width: 901px)");
  const aim = () => chapters.forEach((a) => { a.target = wide.matches ? "lecteur" : ""; });
  wide.addEventListener("change", aim);
  aim();
  chapters.forEach((a) => a.addEventListener("click", () => chapters.forEach((b) => {
    if (b === a) b.setAttribute("aria-current", "true"); else b.removeAttribute("aria-current");
  })));
}

// Ouverture : le chiffre part de la formule (2 890) et descend jusqu'à la vraie dépense (2 630), le propos du site.
// Les lecteurs d'écran lisent directement la valeur finale.
const heroFigure = document.querySelector(".figure-block strong");
if (heroFigure && !calm) {
  const [to, from] = [Number(heroFigure.dataset.to), Number(heroFigure.dataset.from)];
  const shown = Object.assign(document.createElement("span"), { textContent: heroFigure.textContent });
  shown.setAttribute("aria-hidden", "true");
  const real = Object.assign(document.createElement("span"), { className: "sr", textContent: heroFigure.textContent });
  heroFigure.replaceChildren(shown, real);
  const format = (n) => Math.round(n).toLocaleString(document.documentElement.lang === "fr" ? "fr-FR" : "en-GB");
  shown.textContent = format(from);
  const count = () => setTimeout(() => {
    const t0 = performance.now();
    const step = (now) => {
      const k = Math.min(1, (now - t0) / 1400);
      shown.textContent = format(from + (to - from) * (1 - (1 - k) ** 4));
      if (k < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  }, 1100);
  if (document.documentElement.matches(".opening:not(.opened)")) addEventListener("np-opened", count, { once: true });
  else count();
}

// Méthode : les carrés du filtre et de la dépense partent des pesées dispersées, puis se rangent (ruban, puis lignes).
const diagram = document.querySelector(".diagram");
if (diagram && !calm) {
  const cells = [...diagram.querySelectorAll("rect")];
  cells.slice(48).forEach((cell, i) => {
    const from = cells[i % 48];   // chaque carré rangé vient d'une pesée du bruit
    const dx = from.x.baseVal.value - cell.x.baseVal.value, dy = from.y.baseVal.value - cell.y.baseVal.value;
    cell.style.setProperty("--from", `translate(${dx.toFixed(1)}px, ${dy.toFixed(1)}px)`);
    cell.style.setProperty("--o", "1");
    cell.style.setProperty("--d", `${((i < 48 ? 0.15 : 0.6) + (i % 48) * 0.012).toFixed(3)}s`);
  });
}

// Courbe de Hall : sa forme ne dépend pas du poids ; les repères et le chiffre à 12 mois suivent le poids saisi.
const hallFigure = document.querySelector(".hall");
function hallFor(weight) {
  if (!hallFigure) return;
  hallFigure.querySelectorAll("[data-delta]").forEach((tick) => { tick.textContent = Math.round(weight + Number(tick.dataset.delta)); });
  const kg = (d) => (weight + Number(d)).toLocaleString(lang === "fr" ? "fr-FR" : "en-GB", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
  hallFigure.querySelector(".hall-gap").textContent = hallFigure.dataset.template
    .replace("{hall}", kg(hallFigure.dataset.dhall)).replace("{rule}", kg(hallFigure.dataset.drule));
}

// Calculateur : formule de Mifflin-St Jeor et coefficients d'activité de l'application (app/science.py).
const lang = document.documentElement.lang;
const number = (n) => Math.round(n).toLocaleString(lang === "fr" ? "fr-FR" : "en-GB");
const form = document.getElementById("calc");
if (form) {
  const output = form.querySelector(".calc-result");
  const status = document.getElementById("calc-status");
  let pending = 0, ready = false;   // pas d'annonce au chargement de la page
  const update = () => {
    const v = (name) => Number(form.elements[name].value);
    const age = v("age"), height = v("height"), weight = v("weight"), activity = v("activity");
    // Saisie hors bornes : on le dit (champ marqué invalide, bornes lues dans min et max) au lieu de garder l'ancien chiffre.
    const wrong = ["age", "height", "weight"].find((name) => !form.elements[name].checkValidity() || form.elements[name].value === "");
    ["age", "height", "weight"].forEach((name) => form.elements[name].setAttribute("aria-invalid", String(name === wrong)));
    clearTimeout(pending);
    if (wrong) {
      const field = form.elements[wrong];
      const text = `${field.labels[0].firstChild.textContent.trim()}${lang === "fr" ? " :" : ":"} ${field.min}–${field.max}`;
      output.querySelector(".calc-line").textContent = text;
      status.textContent = text;
      return;
    }
    const sex = form.elements.sex.value;
    const bmr = 10 * weight + 6.25 * height - 5 * age + (sex === "M" ? 5 : -161);
    const total = bmr * activity;
    count(output.querySelector(".calc-figure"), total);
    hallFor(weight);
    const line = output.querySelector(".calc-line");
    const text = output.dataset.templateRange.split(/\{low\}|\{high\}/);
    line.replaceChildren(`${output.dataset.templateFormula}. ${text[0]}`, Object.assign(document.createElement("b"),
      { textContent: number(total * 0.85) }), text[1], Object.assign(document.createElement("b"),
      { textContent: number(total * 1.15) }), text[2]);
    // Lecteurs d'écran : une seule annonce, une fois la saisie posée, plutôt que chaque image du compteur.
    if (ready) pending = setTimeout(() => { status.textContent = `${number(total)} ${line.textContent}`; }, 500);
  };
  // Le chiffre glisse vers sa nouvelle valeur (un quart de seconde), sans bouger la mise en page.
  let shown = null, frame = 0;
  function count(el, target) {
    cancelAnimationFrame(frame);
    if (calm || shown === null) { shown = target; el.textContent = number(target); return; }
    const start = shown, t0 = performance.now();
    const step = (now) => {
      const k = Math.min(1, (now - t0) / 250);
      shown = start + (target - start) * (1 - (1 - k) ** 3);
      el.textContent = number(shown);
      if (k < 1) frame = requestAnimationFrame(step);
    };
    frame = requestAnimationFrame(step);
  }
  form.addEventListener("input", update);
  form.addEventListener("submit", (event) => event.preventDefault());
  update();
  ready = true;
}

// Nuage : un point par personne. Les onglets font glisser chaque point vers l'estimation de la méthode choisie,
// dont l'onglet porte l'écart moyen ; au survol, les points proches grossissent et le plus proche affiche ses valeurs.
const plot = document.querySelector(".scatter");
const tabs = document.querySelectorAll("[data-tab]");
if (plot && tabs.length) {
  const [lo, hi, , span] = plot.dataset.scale.split(" ").map(Number);
  const keys = plot.dataset.keys.split(" ");
  const y = (v) => 12 + span - (Math.min(Math.max(v, lo), hi) - lo) / (hi - lo) * span;
  const dots = [...plot.querySelectorAll(".dots circle")].map((c) => {
    const v = c.dataset.v.split(" ").map(Number);   // mesurée, puis une estimation par méthode
    c.style.setProperty("--d", `${(((v[0] - lo) / (hi - lo)) * 0.35).toFixed(3)}s`);
    return { c, v, x: Number(c.getAttribute("cx")), base: Number(c.getAttribute("cy")), r: 2.3 };
  });
  let active = 0;
  // Arrivée : chaque point part de la diagonale (une estimation parfaite) et s'en écarte jusqu'à l'erreur réelle.
  if (!calm) {
    for (const d of dots) d.c.style.transform = `translateY(${(y(d.v[0]) - d.base).toFixed(1)}px)`;
    new IntersectionObserver((entries, observer) => {
      if (!entries[0].isIntersecting) return;
      observer.disconnect();
      setTimeout(() => { if (active === 0) for (const d of dots) d.c.style.transform = "translateY(0px)"; }, 350);
    }, { threshold: 0.45 }).observe(plot);
  }

  const select = (button) => {
    active = Math.max(0, keys.indexOf(button.dataset.tab));
    tabs.forEach((tab) => {   // onglets ARIA : un seul arrêt de tabulation, sur l'onglet choisi
      tab.setAttribute("aria-selected", String(tab === button));
      tab.tabIndex = tab === button ? 0 : -1;
    });
    document.getElementById("nuage").setAttribute("aria-labelledby", button.id);
    plot.dataset.active = keys[active];
    for (const d of dots) d.c.style.transform = `translateY(${(y(d.v[active + 1]) - d.base).toFixed(1)}px)`;
    hide();
  };
  tabs.forEach((tab, i) => {
    tab.addEventListener("click", () => select(tab));
    tab.addEventListener("keydown", (event) => {   // flèches gauche et droite entre les onglets
      const moves = { ArrowRight: i + 1, ArrowLeft: i + tabs.length - 1, Home: 0, End: tabs.length - 1 };
      if (!(event.key in moves)) return;
      event.preventDefault();
      const next = tabs[moves[event.key] % tabs.length];
      next.focus();
      select(next);
    });
  });

  // Loupe et étiquette : décoratives (aria-hidden), la figure garde sa description pour les lecteurs d'écran.
  const svg = (name, attrs = {}) => Object.entries(attrs).reduce((el, [k, val]) => (el.setAttribute(k, val), el),
    document.createElementNS("http://www.w3.org/2000/svg", name));
  const tip = svg("g", { class: "tip", "aria-hidden": "true", visibility: "hidden" });
  const box = tip.appendChild(svg("rect", { rx: 3, height: 24 }));
  const label = tip.appendChild(svg("text"));
  plot.appendChild(tip);
  const RADIUS = 20;
  let focused = null;

  function hide() {
    for (const d of dots) if (d.r !== 2.3) { d.r = 2.3; d.c.setAttribute("r", "2.3"); d.c.classList.remove("near"); }
    focused?.c.classList.remove("focus");
    focused = null;
    tip.setAttribute("visibility", "hidden");
  }
  const point = plot.createSVGPoint();
  const track = (event) => {
    point.x = event.clientX; point.y = event.clientY;
    const p = point.matrixTransform(plot.getScreenCTM().inverse());
    let best = null, bestDistance = 14;
    for (const d of dots) {
      d.distance = Math.hypot(d.x - p.x, y(d.v[active + 1]) - p.y);
      if (d.distance < bestDistance) { bestDistance = d.distance; best = d; }
    }
    for (const d of dots) {   // loupe : les voisins grossissent un peu, le point visé nettement
      const r = d === best ? 5 : d.distance < RADIUS ? 2.3 + 1.7 * (1 - d.distance / RADIUS) : 2.3;
      if (Math.abs(r - d.r) > 0.05) { d.r = r; d.c.setAttribute("r", r.toFixed(2)); d.c.classList.toggle("near", r > 2.3); }
    }
    if (best !== focused) {
      focused?.c.classList.remove("focus");
      focused = best;
      if (best) { best.c.classList.add("focus"); best.c.parentNode.appendChild(best.c); }   // au premier plan
    }
    if (!best) { tip.setAttribute("visibility", "hidden"); return; }
    label.textContent = plot.dataset.tip.replace("{m}", Math.round(best.v[0])).replace("{e}", Math.round(best.v[active + 1]));
    const width = label.getComputedTextLength() + 16;
    const by = y(best.v[active + 1]);
    const left = Math.min(Math.max(best.x - width / 2, 46), 428 - width);
    const top = by - 34 < 14 ? by + 12 : by - 34;
    box.setAttribute("x", left.toFixed(1)); box.setAttribute("y", top.toFixed(1)); box.setAttribute("width", width.toFixed(1));
    label.setAttribute("x", (left + 8).toFixed(1)); label.setAttribute("y", (top + 16.5).toFixed(1));
    tip.setAttribute("visibility", "visible");
  };
  plot.addEventListener("pointermove", track);
  plot.addEventListener("pointerdown", track);   // au doigt : un appui montre le point le plus proche
  plot.addEventListener("pointerleave", hide);
  document.addEventListener("keydown", (event) => { if (event.key === "Escape") hide(); });   // WCAG 1.4.13
}

// Trajet d'une question (app/chatbot.py) : un jeton parcourt les étapes ; chacune dit ce qui s'y est passé. Une étape
// sautée (garde-fou, panne) se franchit par une voie de contournement. Les réponses sont celles de l'application.
const routeBox = document.querySelector(".route");
if (routeBox) {
  const { scenarios, states } = JSON.parse(routeBox.dataset.route);
  const ask = routeBox.querySelector(".route-ask");
  const stops = [...routeBox.querySelectorAll(".route-line li")];
  const token = routeBox.querySelector(".route-token");
  const track = token.parentElement;
  const reply = routeBox.querySelector(".route-reply");
  const question = routeBox.querySelector(".route-question");
  const logValues = routeBox.querySelectorAll(".route-log dd");
  const narrow = matchMedia("(max-width: 900px)");
  const last = stops.length - 1;
  let run = 0, at = last, turn = 0;

  const spot = (i) => {   // centre du repère de l'arrêt i, dans le repère de la piste (jeton de 24 px)
    const m = stops[i].querySelector(".route-mark").getBoundingClientRect(), o = track.getBoundingClientRect();
    return [m.left + m.width / 2 - o.left - 12, m.top + m.height / 2 - o.top - 12];
  };
  const place = ([x, y], deg = turn) => `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px) rotate(${deg}deg)`;
  const park = () => { if (!routeBox.classList.contains("running")) token.style.transform = place(spot(at)); };
  const show = (i, [state, detail]) => {
    stops[i].dataset.state = state;
    stops[i].querySelector(".sr").textContent = `, ${states[state]}`;
    stops[i].querySelector(".route-detail").textContent = detail;
  };
  const finish = (s) => {
    reply.textContent = s.answer;   // texte seulement, jamais du HTML
    s.log.forEach((value, i) => { logValues[i].textContent = value; });
    routeBox.classList.remove("running");
  };

  async function play() {
    const id = ++run, key = ask.elements.q.value, down = ask.elements.down.checked;
    const s = scenarios[key][down && scenarios[key].panne ? "panne" : "normal"];
    question.textContent = scenarios[key].q;
    token.getAnimations().forEach((a) => a.cancel());
    stops.forEach((li) => { li.classList.remove("here"); delete li.dataset.via; });
    if (calm) { s.steps.forEach((step, i) => show(i, step)); at = last; finish(s); park(); return; }
    routeBox.classList.add("running");
    stops.forEach((li) => { delete li.dataset.state; li.querySelector(".route-detail").textContent = ""; });
    let from = spot(0);
    token.style.transform = place(from);
    for (let i = 0; i <= last; i++) {
      if (s.steps[i][0] === "skip") { show(i, s.steps[i]); continue; }
      if (i > 0) {
        const to = spot(i), jump = s.steps[i - 1][0] === "skip";
        const [dx, dy] = narrow.matches ? [-14, 0] : [0, -36];   // voie de contournement, au-dessus de la ligne
        const frames = jump
          ? [{ transform: place(from) }, { transform: place([from[0] + dx, from[1] + dy], turn + 30), offset: 0.2 },
             { transform: place([to[0] + dx, to[1] + dy], turn + 60), offset: 0.8 }, { transform: place(to, turn + 90) }]
          : [{ transform: place(from) }, { transform: place(to, turn + 90) }];
        const move = token.animate(frames, { duration: jump ? 1000 : 480, easing: "cubic-bezier(0.65, 0, 0.35, 1)", fill: "forwards" });
        try { await move.finished; } catch { return; }   // une autre question a été choisie en route
        if (id !== run) return;
        move.commitStyles();
        move.cancel();
        turn += 90;   // le carré roule d'un quart de tour par étape
        if (jump) stops[i].dataset.via = "contournement";
        from = to;
      }
      stops.forEach((li) => li.classList.toggle("here", li === stops[i]));
      show(i, s.steps[i]);
      at = i;
      await new Promise((resolve) => setTimeout(resolve, 260));
      if (id !== run) return;
    }
    finish(s);
  }

  ask.addEventListener("change", play);
  ask.addEventListener("submit", (event) => event.preventDefault());
  new ResizeObserver(park).observe(track);
  if (!calm) {   // une première fois, quand la piste entre à l'écran
    new IntersectionObserver((entries, observer) => {
      if (!entries[0].isIntersecting) return;
      observer.disconnect();
      play();
    }, { threshold: 0.6 }).observe(track);
  }
}

// Installation : un bouton Copier par système, avec une confirmation lisible par les lecteurs d'écran.
for (const code of navigator.clipboard ? document.querySelectorAll(".commands pre") : []) {
  const fr = lang === "fr";
  const button = Object.assign(document.createElement("button"), { type: "button", className: "copy", textContent: fr ? "Copier" : "Copy" });
  const said = Object.assign(document.createElement("span"), { className: "sr" });
  said.setAttribute("role", "status");
  button.setAttribute("aria-describedby", code.previousElementSibling.id);   // Windows, ou Linux et macOS
  button.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(code.querySelector("code").textContent.trim());
      button.textContent = said.textContent = fr ? "Copié" : "Copied";
    } catch {   // presse-papiers refusé : on le dit, la commande reste sélectionnable à la main
      button.textContent = said.textContent = fr ? "Copie impossible" : "Copy failed";
    }
    setTimeout(() => { button.textContent = fr ? "Copier" : "Copy"; }, 1800);
  });
  code.after(button, said);
}
