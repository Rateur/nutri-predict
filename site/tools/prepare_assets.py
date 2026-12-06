"""Prépare les fichiers du site à partir des sources (à lancer en local, le résultat est versionné).

- data/scatter.json : prédit contre mesuré (DXA) sur le test 2017-2018, pour le modèle, RFM et Deurenberg
- img/*.webp : gravures Vilmorin-Andrieux passées en bichromie verte, captures de l'application recadrées
- fonts/schibsted-grotesk.woff2 : police variable réduite aux caractères du site (400 à 800)

Lancement : python site/tools/prepare_assets.py <dossier des originaux> <police variable .ttf>
(dépendances de développement + fonttools et brotli pour la police)
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "site" / "assets"
sys.path.insert(0, str(ROOT))

INK, PAPER = (0x17, 0x42, 0x1F), (0xF3, 0xF8, 0xF1)   # vert-800 sur vert-50 : impression deux couleurs

ENGRAVINGS = {   # fichier original -> nom publié
    "chou-a-grosses-cotes.jpg": "chou",
    "haricot-gloire-de-lyon.jpg": "haricot",
    "navets-vilmorin.jpg": "navets",
    "carottes-rouges-vilmorin.jpg": "carottes",
    "artichaut-perpetuel-vilmorin-andrieux-1904.png": "artichaut",
    "laitue-bossin-vilmorin-andrieux-1904.png": "laitue",
    "laitue-d-alger-vilmorin-andrieux-1904.png": "laitues",
    "poireau-de-bulgarie-vilmorin-andrieux-1904.png": "poireau",
}
CAPTURES = {     # capture -> (nom publié, recadrage gauche, haut, droite, bas)
    "04-coach.png": ("coach", 140, 205, 985, 945),
    "04-coach.png#calcule": ("coach-calcule", 140, 205, 985, 575),     # dépense réelle, chiffre de l'outil
    "04-coach.png#sources": ("coach-sources", 140, 578, 985, 945),     # page de Santé publique France citée
    "04-coach.png#garde-fou": ("coach-garde-fou", 140, 950, 985, 1230),  # garde-fou avant le modèle de langage
    "06-profil-antecedents.png": ("antecedents", 130, 625, 890, 875),
    "02-bilan.png": ("bilan", 130, 100, 1300, 500),
    "03-journal.png": ("journal", 630, 180, 1300, 760),
}


def duotone(src: Path, dest: Path, size: int = 1200) -> None:
    gray = ImageOps.autocontrast(ImageOps.grayscale(Image.open(src)), cutoff=1)
    gray.thumbnail((size, size))
    ImageOps.colorize(gray, black=INK, white=PAPER).save(dest, "WEBP", quality=70, method=6)


def scatter() -> dict:
    from app.bodyfat import INPUTS, BodyFatModel, deurenberg, rfm
    data = pd.read_parquet(ROOT / "data" / "processed" / "bodyfat.parquet")
    test = data[data["cycle"] == "2017-2018"].reset_index(drop=True)
    model = BodyFatModel.load()
    predictions = {"modele": model.pipeline.predict(test[INPUTS]), "rfm": rfm(test).to_numpy(),
                   "deurenberg": deurenberg(test).to_numpy()}
    sample = np.random.default_rng(7).choice(len(test), size=min(700, len(test)), replace=False)
    truth = test["body_fat_pct"].to_numpy()
    card = model.card["test"]
    return {"n": int(len(test)), "points": [round(float(truth[i]), 1) for i in sample],
            "series": {k: {"mae": round(card[k]["mae"], 2), "y": [round(float(v[i]), 1) for i in sample]}
                       for k, v in predictions.items()}}


def subset_font(ttf: Path, dest: Path) -> None:
    from fontTools import subset
    from fontTools.ttLib import TTFont
    from fontTools.varLib.instancer import instantiateVariableFont
    font = instantiateVariableFont(TTFont(ttf), {"wght": (400, 800)})
    options = subset.Options()
    options.flavor, options.layout_features = "woff2", ["kern", "liga", "tnum", "case", "ccmp", "locl", "mark", "mkmk"]
    unicodes = list(range(0x20, 0x7F)) + list(range(0xA0, 0x100)) + [0x152, 0x153, 0x2009, 0x2013, 0x2014, 0x2019,
                                                                       0x201C, 0x201D, 0x2026, 0x202F, 0x20AC, 0x2192,
                                                                       0x2212, 0x2248, 0x00B1]
    sub = subset.Subsetter(options)
    sub.populate(unicodes=unicodes)
    sub.subset(font)
    font.flavor = "woff2"
    font.save(dest)


def main(originals: str, ttf: str) -> None:
    src = Path(originals)
    (OUT / "img").mkdir(parents=True, exist_ok=True)
    (OUT / "fonts").mkdir(parents=True, exist_ok=True)
    (OUT / "data").mkdir(parents=True, exist_ok=True)
    for name, out in ENGRAVINGS.items():
        duotone(src / name, OUT / "img" / f"{out}.webp")
    for name, (out, *box) in CAPTURES.items():
        image = Image.open(ROOT / "docs" / "captures" / name.split("#")[0]).convert("RGB").crop(tuple(box))
        image.save(OUT / "img" / f"{out}.webp", "WEBP", quality=88, method=6)
    avatar = Image.open(src / "avatar.png").convert("RGB")
    avatar.thumbnail((320, 320))
    avatar.save(OUT / "img" / "portrait.webp", "WEBP", quality=90)
    (OUT / "data" / "scatter.json").write_text(json.dumps(scatter(), separators=(",", ":")), encoding="utf-8")
    subset_font(Path(ttf), OUT / "fonts" / "schibsted-grotesk.woff2")
    for f in sorted(OUT.rglob("*.*")):
        print(f"{f.relative_to(OUT)}  {f.stat().st_size // 1024} Ko")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
