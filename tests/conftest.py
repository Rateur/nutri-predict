"""Configuration commune des tests : base SQLite temporaire et secrets éphémères.

Les variables d'environnement sont posées AVANT l'import de l'application, qui lit sa
configuration au chargement. Aucun secret réel n'est utilisé dans les tests.
"""
import base64
import os
import tempfile
from pathlib import Path

_TMP = Path(tempfile.mkdtemp(prefix="nutripredict-tests-"))
os.environ.setdefault("DATABASE_URL", f"sqlite:///{(_TMP / 'test.db').as_posix()}")
os.environ.setdefault("ENCRYPTION_KEY", base64.urlsafe_b64encode(os.urandom(32)).decode())
os.environ.setdefault("JWT_SECRET", base64.urlsafe_b64encode(os.urandom(32)).decode())
os.environ.setdefault("DATA_API_KEYS", "cle-partenaire-test")
os.environ.setdefault("LLM_API_KEY", "")
os.environ.setdefault("OMP_NUM_THREADS", "1")  # comme dans l'image Docker : un fil par cœur bloque sur une machine chargée
os.environ.setdefault("ALERT_WEBHOOK_TOKEN", "jeton-webhook-test")
