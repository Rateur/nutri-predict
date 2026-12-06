// NutriPredict — site : apparitions, calculateur de la formule, nuage de points animé.
// La page est complète sans ce script ; il n'ajoute que le calcul en direct, les onglets et le mouvement.
document.documentElement.classList.add("js");

// Apparitions : chaque bloc monte une fois en entrant dans l'écran, avec un léger décalage entre voisins.
const seen = new IntersectionObserver((entries) => {
  for (const entry of entries) {
    if (!entry.isIntersecting) continue;
    entry.target.classList.add("in");
    seen.unobserve(entry.target);
  }
}, { rootMargin: "0px 0px -10% 0px" });
document.querySelectorAll("section").forEach((section) => {
  section.querySelectorAll("[data-reveal]").forEach((el, i) => {
    el.style.setProperty("--delay", `${i * 0.075}s`);
    seen.observe(el);
  });
});

const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;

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
  const update = () => {
    const v = (name) => Number(form.elements[name].value);
    const age = v("age"), height = v("height"), weight = v("weight"), activity = v("activity");
    if (!(age >= 18 && age <= 90 && height >= 130 && height <= 210 && weight >= 35 && weight <= 250)) return;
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
}

// Nuage : un point par personne. Les onglets font glisser chaque point vers l'estimation de la méthode choisie,
// avec son écart moyen ; au survol, les points proches grossissent et le plus proche affiche ses valeurs.
const plot = document.querySelector(".scatter");
const tabs = document.querySelectorAll("[data-tab]");
if (plot && tabs.length) {
  const [lo, hi, , span] = plot.dataset.scale.split(" ").map(Number);
  const keys = plot.dataset.keys.split(" ");
  const maes = plot.dataset.maes.split(" ").map(Number);
  const output = document.getElementById("mae");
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
    output.textContent = maes[active].toLocaleString(lang === "fr" ? "fr-FR" : "en-GB", { minimumFractionDigits: 2 });
    hide();
  };
  tabs.forEach((tab, i) => {
    tab.addEventListener("click", () => select(tab));
    tab.addEventListener("keydown", (event) => {   // flèches gauche et droite entre les onglets
      if (event.key !== "ArrowRight" && event.key !== "ArrowLeft") return;
      const next = tabs[(i + (event.key === "ArrowRight" ? 1 : tabs.length - 1)) % tabs.length];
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
}

// Installation : copier les commandes, avec une confirmation lisible par les lecteurs d'écran.
const code = document.querySelector(".band pre");
if (code && navigator.clipboard) {
  const fr = lang === "fr";
  const button = Object.assign(document.createElement("button"), { type: "button", className: "copy", textContent: fr ? "Copier" : "Copy" });
  button.setAttribute("aria-live", "polite");
  button.addEventListener("click", async () => {
    await navigator.clipboard.writeText(code.querySelector("code").textContent.trim());
    button.textContent = fr ? "Copié" : "Copied";
    setTimeout(() => { button.textContent = fr ? "Copier" : "Copy"; }, 1800);
  });
  code.append(button);
}

// Captures : un clic les ouvre en taille réelle dans une fenêtre modale (Échap ou Fermer) ; sans script, le lien
// ouvre l'image elle-même.
const lightbox = document.querySelector(".lightbox");
if (lightbox?.showModal) {
  const picture = lightbox.appendChild(document.createElement("img"));   // créée ici : jamais d'image vide dans la page
  document.querySelectorAll(".zoom").forEach((link) => link.addEventListener("click", (event) => {
    event.preventDefault();
    const img = link.querySelector("img");
    picture.src = link.href;
    picture.alt = img.alt;
    lightbox.showModal();
  }));
  lightbox.querySelector(".lightbox-close").addEventListener("click", () => lightbox.close());
  lightbox.addEventListener("click", (event) => { if (event.target === lightbox) lightbox.close(); });   // clic sur le fond
}
