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
    output.querySelector(".calc-figure").textContent = number(total);
    const line = output.querySelector(".calc-line");
    const text = output.dataset.templateRange.split(/\{low\}|\{high\}/);
    line.replaceChildren(`${output.dataset.templateFormula}. ${text[0]}`, Object.assign(document.createElement("b"),
      { textContent: number(total * 0.85) }), text[1], Object.assign(document.createElement("b"),
      { textContent: number(total * 1.15) }), text[2]);
  };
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

  const select = (button) => {
    active = Math.max(0, keys.indexOf(button.dataset.tab));
    tabs.forEach((tab) => tab.setAttribute("aria-selected", String(tab === button)));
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
