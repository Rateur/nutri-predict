"""Extraction 2/5 — fichier (C1) : table de composition nutritionnelle Ciqual 2025 de l'ANSES.

Dépôt officiel sur l'entrepôt Recherche Data Gouv (doi:10.57745/RDMHWY), Licence Ouverte Etalab 2.0.
Le site ciqual.anses.fr étant en maintenance en décembre 2026, on lit la version déposée
sur l'entrepôt, qui est aussi la plus récente (3 484 aliments).
Seules les colonnes utiles au coach sont gardées, sans nettoyage (fait dans build_datasets).
Sortie : data/raw/ciqual.parquet

Lancement : python -m pipeline.extract_ciqual
"""
import re
import sys

import pandas as pd

from pipeline.common import RAW, download, get_logger

log = get_logger("extract_ciqual")

URL = "https://entrepot.recherche.data.gouv.fr/api/access/datafile/666260"  # Table Ciqual 2025 (xlsx)
OUTPUT = RAW / "ciqual.parquet"

# Intitulé Ciqual -> nom de colonne interne. Les intitulés du fichier contiennent des retours
# à la ligne à la place des espaces et des « / » : on compare des clés normalisées.
WANTED = {
    "alim_code": "ciqual_code",
    "alim_nom_fr": "name",
    "alim_grp_nom_fr": "group",
    "Energie, Règlement UE N° 1169/2011 (kcal/100 g)": "kcal",
    "Protéines, N x facteur de Jones (g/100 g)": "protein_g",
    "Glucides (g/100 g)": "carbs_g",
    "Lipides (g/100 g)": "fat_g",
    "Sucres (g/100 g)": "sugars_g",
    "Fibres alimentaires (g/100 g)": "fiber_g",
    "AG saturés (g/100 g)": "sat_fat_g",
    "Sel chlorure de sodium (g/100 g)": "salt_g",
}


def _key(label: str) -> str:
    return re.sub(r"[\s/]+", "", str(label)).lower()


def select_columns(frame: pd.DataFrame) -> pd.DataFrame:
    by_key = {_key(c): c for c in frame.columns}
    missing = [label for label in WANTED if _key(label) not in by_key]
    if missing:
        raise ValueError(f"colonnes Ciqual introuvables : {missing}")
    return frame[[by_key[_key(label)] for label in WANTED]].set_axis(list(WANTED.values()), axis=1)


def main() -> int:
    try:
        path = download(URL, RAW / "ciqual_2025.xlsx")
        frame = select_columns(pd.read_excel(path, dtype=str))
    except Exception as exc:
        log.error("extraction Ciqual échouée : %s", exc)
        return 1
    frame.to_parquet(OUTPUT, index=False)
    log.info("%d aliments écrits dans %s", len(frame), OUTPUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
