// NutriPredict — site : apparitions, calculateur de la formule, onglets du nuage de points.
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

// Onglets : NutriPredict, RFM, Deurenberg sur le même nuage, avec l'écart moyen de chacun.
const tabs = document.querySelectorAll("[data-tab]");
const mae = document.querySelector("[data-mae]");
const select = (button) => {
  tabs.forEach((tab) => tab.setAttribute("aria-selected", String(tab === button)));
  document.querySelectorAll(".scatter .series").forEach((g) => { g.hidden = g.dataset.series !== button.dataset.tab; });
  const series = document.querySelector(`.series[data-series="${button.dataset.tab}"]`);
  mae.textContent = Number(series.dataset.mae).toLocaleString(lang === "fr" ? "fr-FR" : "en-GB", { minimumFractionDigits: 2 });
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
