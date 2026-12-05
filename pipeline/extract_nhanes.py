"""Extraction 1/5 — fichiers de données (C1) : enquête NHANES du CDC (domaine public).

Pour chaque cycle 2011-2018, télécharge trois fichiers SAS XPORT :
- DEMO : sexe, âge, origine déclarée (servira uniquement à l'analyse d'équité, jamais comme variable du modèle)
- BMX  : poids, taille, IMC, tour de taille mesurés par un technicien
- DXX  : composition corporelle mesurée par absorptiométrie biphotonique (DXA), dont le % de masse grasse

Les trois tables sont jointes sur l'identifiant de participant SEQN.
Sortie : data/raw/nhanes_merged.parquet (jeu brut, non nettoyé).

Lancement : python -m pipeline.extract_nhanes
"""
import sys

import pandas as pd

from pipeline.common import RAW, download, get_logger

log = get_logger("extract_nhanes")

URL = "https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/{year}/DataFiles/{table}_{suffix}.xpt"
CYCLES = {"2011-2012": ("2011", "G"), "2013-2014": ("2013", "H"),
          "2015-2016": ("2015", "I"), "2017-2018": ("2017", "J")}
COLUMNS = {
    "DEMO": ["SEQN", "RIAGENDR", "RIDAGEYR", "RIDRETH3"],
    "BMX": ["SEQN", "BMXWT", "BMXHT", "BMXBMI", "BMXWAIST"],
    "DXX": ["SEQN", "DXAEXSTS", "DXDTOPF"],
}
OUTPUT = RAW / "nhanes_merged.parquet"


def extract_cycle(cycle: str) -> pd.DataFrame:
    year, suffix = CYCLES[cycle]
    frames = []
    for table, columns in COLUMNS.items():
        path = download(URL.format(year=year, table=table, suffix=suffix), RAW / "nhanes" / f"{table}_{suffix}.xpt")
        frame = pd.read_sas(path, format="xport")
        missing = set(columns) - set(frame.columns)
        if missing:
            raise ValueError(f"{table}_{suffix} : colonnes absentes {missing}")
        frames.append(frame[columns])
    merged = frames[0]
    for frame in frames[1:]:
        merged = merged.merge(frame, on="SEQN", how="inner")
    merged["cycle"] = cycle
    log.info("cycle %s : %d participants avec DXA", cycle, len(merged))
    return merged


def main() -> int:
    try:
        data = pd.concat([extract_cycle(c) for c in CYCLES], ignore_index=True)
    except Exception as exc:  # erreur réseau ou fichier inattendu : on s'arrête proprement
        log.error("extraction NHANES échouée : %s", exc)
        return 1
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    data.to_parquet(OUTPUT, index=False)
    log.info("%d lignes écrites dans %s", len(data), OUTPUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
