"""Outils partagés par les scripts du pipeline : chemins, journalisation, téléchargement avec reprises."""
import logging
import os
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
# Open Food Facts demande un User-Agent identifiant le client : à personnaliser via l'environnement.
USER_AGENT = os.getenv("PIPELINE_USER_AGENT", "educational-data-pipeline/2.0")


def get_logger(name: str) -> logging.Logger:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s | %(message)s")
    return logging.getLogger(name)


def download(url: str, dest: Path, retries: int = 3, timeout: float = 120) -> Path:
    """Télécharge `url` dans `dest`. Ne retélécharge pas un fichier déjà présent (cache local).

    Écrit d'abord dans un fichier `.part` puis renomme : un téléchargement interrompu
    ne laisse jamais un fichier corrompu à la place du bon.
    """
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    for attempt in range(1, retries + 1):
        try:
            with httpx.stream("GET", url, headers={"User-Agent": USER_AGENT},
                              timeout=timeout, follow_redirects=True) as response:
                response.raise_for_status()
                with open(tmp, "wb") as f:
                    for chunk in response.iter_bytes():
                        f.write(chunk)
            tmp.replace(dest)
            return dest
        except httpx.HTTPError:
            tmp.unlink(missing_ok=True)
            if attempt == retries:
                raise
            time.sleep(2 ** attempt)
    return dest
