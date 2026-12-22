// Ouverture : la feuille du logo se dessine, puis s'ouvre sur la page. Chargé avant l'affichage, sinon la page clignoterait.
// Une fois par visite ; jamais si le mouvement est réduit, ni en arrivant sur une ancre. La page reste utilisable dessous.
(() => {
  const root = document.documentElement;
  let seen = true;
  try { seen = sessionStorage.getItem("np_opening"); sessionStorage.setItem("np_opening", "1"); } catch { /* stockage refusé : pas d'ouverture */ }
  if (seen || location.hash || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  root.classList.add("opening");
  let done = false;
  const open = () => {
    if (done) return;
    done = true;
    root.classList.add("opened");
    dispatchEvent(new Event("np-opened"));
    setTimeout(() => root.classList.remove("opening", "opened"), 1100);
  };
  // La page s'ouvre quand le dessin est fini et que sa première image et ses polices sont prêtes ; au plus tard après
  // 3,2 s, ou au premier geste.
  addEventListener("DOMContentLoaded", async () => {
    const drawing = document.querySelector(".opening-screen").getAnimations({ subtree: true }).map((a) => a.finished);
    await Promise.allSettled([...drawing, document.fonts.ready, document.querySelector(".hero-picture img")?.decode()]);
    setTimeout(open, 160);   // un temps pour voir le logo entier
  });
  setTimeout(open, 3200);
  for (const gesture of ["pointerdown", "keydown", "wheel", "touchmove"]) addEventListener(gesture, open, { once: true, passive: true });
})();
