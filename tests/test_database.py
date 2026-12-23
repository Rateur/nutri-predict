"""Tests de la base : chiffrement, contraintes, import idempotent, purge RGPD, extraction SQL."""
import hashlib
import re
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pandas as pd
import pytest
from sqlalchemy import func, inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import engine, init_db, make_engine
from app.models import ChatEvent, Food, Measurement, PredictionLog, Profile, RefreshToken, User
from app.routers.foods import search_foods
from app.security import hash_password, verify_password
from pipeline import extract_app_db
from pipeline.import_db import COLUMNS, import_foods, search_key
from pipeline.purge import purge

TABLES = ("entree_journal", "mesure", "profil", "jeton_renouvellement", "evenement_chat",
          "journal_prediction", "utilisateur", "aliment")


def _empty(s: Session) -> None:
    for table in TABLES:
        s.execute(text(f"DELETE FROM {table}"))  # noqa: S608 (noms de tables fixes)
    s.commit()


@pytest.fixture()
def session():
    """Base vide avant et après chaque test : les modules de test partagent le même fichier SQLite."""
    init_db()
    with Session(engine) as s:
        _empty(s)
        yield s
        s.rollback()
        _empty(s)


def _user(email="a@b.fr", last_seen=None):
    return User(email=email, password_hash=hash_password("motdepasse-solide"), health_consent_at=datetime.now(UTC),
                last_seen_at=last_seen or datetime.now(UTC))


def test_health_data_is_encrypted_at_rest(session):
    user = _user()
    user.profile = Profile(sex="F", birth_year=1990, height_cm=165.0, activity="actif", goal="perte")
    session.add(user)
    session.flush()
    session.add(Measurement(user_id=user.id, day=date(2026, 12, 1), weight_kg=64.2))
    session.commit()
    raw = session.execute(text("SELECT weight_kg FROM mesure")).scalar_one()
    assert "64.2" not in raw and len(raw) > 30                      # illisible en base
    assert session.scalars(select(Measurement)).one().weight_kg == 64.2  # lisible dans l'application


def test_account_is_deleted_by_the_database_even_with_unreadable_data(session):
    """L'effacement (RGPD, art. 17) ne lit ni ne déchiffre les données : la base supprime les lignes liées."""
    user = _user()
    user.profile = Profile(sex="F", birth_year=1990, height_cm=165.0, activity="actif", goal="perte")
    user.measurements = [Measurement(day=date(2026, 12, 1), weight_kg=64.2)]
    session.add(user)
    session.commit()
    session.execute(text("UPDATE mesure SET weight_kg = 'illisible'"))
    session.commit()
    session.delete(user)
    session.commit()
    assert [session.execute(text(f"SELECT count(*) FROM {t}")).scalar_one()  # noqa: S608 (noms de tables fixes)
            for t in ("utilisateur", "profil", "mesure")] == [0, 0, 0]


def test_password_hashing():
    stored = hash_password("motdepasse-solide")
    assert stored.startswith("scrypt$") and "motdepasse" not in stored
    assert verify_password("motdepasse-solide", stored)
    assert not verify_password("mauvais", stored)
    # les paramètres sont gardés avec le hachage ; les comptes créés avant la 2.3.3 (sans eux) restent valides
    assert stored.startswith("scrypt$16384$8$5$")
    old = "scrypt$" + "00" * 16 + "$" + hashlib.scrypt(b"ancien", salt=bytes(16), n=2 ** 14, r=8, p=1, dklen=32).hex()
    assert verify_password("ancien", old) and not verify_password("autre", old) and not verify_password("x", "scrypt$casse")


def test_one_measurement_per_day(session):
    user = _user()
    session.add(user)
    session.flush()
    session.add_all([Measurement(user_id=user.id, day=date(2026, 12, 1), weight_kg=70),
                     Measurement(user_id=user.id, day=date(2026, 12, 1), weight_kg=71)])
    with pytest.raises(IntegrityError):
        session.commit()


def test_check_constraint_on_profile(session):
    user = _user()
    user.profile = Profile(sex="X", birth_year=1990, height_cm=165.0, activity="actif", goal="perte")
    session.add(user)
    with pytest.raises(IntegrityError):
        session.commit()


def test_existing_database_is_upgraded(tmp_path):
    """Une base créée avant la 2.3.3 perd la colonne qui reliait un garde-fou de santé au compte, et gagne l'index."""
    old = make_engine(f"sqlite:///{tmp_path / 'ancienne.db'}")
    init_db(old)
    with old.begin() as connection:
        connection.execute(text("ALTER TABLE evenement_chat ADD COLUMN guardrail VARCHAR(40)"))
        connection.execute(text("DROP INDEX ix_entree_journal_day"))
        connection.execute(text(
            "INSERT INTO utilisateur (id, email, password_hash, role, health_consent_at, created_at, last_seen_at)"
            " VALUES (7, 'x@y.fr', 'h', 'user', '2026-12-05', '2026-12-05', '2026-12-05')"))
        connection.execute(text(
            "INSERT INTO evenement_chat (user_id, created_at, provider, latency_ms, prompt_tokens, completion_tokens, tools,"
            " fallback, guardrail) VALUES (7, '2026-12-05', 'regles', 1, 0, 0, '', 0, 'garde_fou_a_effacer')"))
    init_db(old)
    init_db(old)                                                      # relançable
    assert "guardrail" not in {column["name"] for column in inspect(old).get_columns("evenement_chat")}
    assert "ix_entree_journal_day" in {index["name"] for index in inspect(old).get_indexes("entree_journal")}
    with old.connect() as connection:
        assert connection.scalar(text("SELECT count(*) FROM evenement_chat")) == 1        # les échanges sont gardés
        assert connection.scalar(text("SELECT user_id FROM evenement_chat")) is None      # et plus reliés au compte
    old.dispose()
    assert b"garde_fou_a_effacer" not in (tmp_path / "ancienne.db").read_bytes()          # ni dans les pages libérées du fichier


def test_daily_extraction_filter_has_its_own_index(session):
    """Le filtre porte sur la date seule : un index qui commence par le compte, (user_id, day), ne peut pas le servir."""
    assert "WHERE j.day >= :since" in extract_app_db.DAILY_INTAKE.text
    assert "day" in {index["column_names"][0] for index in inspect(engine).get_indexes("entree_journal")}


def test_import_foods_is_idempotent(session):
    frame = pd.DataFrame([
        {"source": "ciqual", "source_id": "13000", "name": "Pomme, crue", "brand": None, "group": "fruits",
         "kcal": 53.6, "protein_g": 0.25, "carbs_g": 11.6, "fat_g": 0.25, "sugars_g": 9.35, "fiber_g": 2.4,
         "sat_fat_g": 0.0, "salt_g": None, "nutriscore": None}])
    assert import_foods(session, frame) == {"ajoutes": 1, "mis_a_jour": 0}
    frame.loc[0, "kcal"] = 54.0
    assert import_foods(session, frame) == {"ajoutes": 0, "mis_a_jour": 1}
    food = session.scalars(select(Food)).one()
    assert food.kcal == 54.0 and food.name_search.startswith("pomme, crue")


def test_import_refreshes_the_search_key_of_scanned_products(session):
    """Un produit ajouté par code-barres n'est pas dans le référentiel : sa clé d'avant la 2.4.0 gardait « œ »."""
    session.add(Food(source="off", source_id="123", name="Œufs plein air", name_search="œufs plein air", group="test", kcal=140))
    session.commit()
    import_foods(session, pd.DataFrame(columns=COLUMNS))
    assert [food.name for food in search_foods(session, "œufs plein air", 5)] == ["Œufs plein air"]


def test_search_key_strips_accents():
    assert search_key("Pâtes COMPLÈTES") == "pates completes"


CIQUAL = """Oeuf cru|Oeuf, blanc (blanc d'oeuf), cru|Oeuf dur|Café, moulu
Café, instantané, sans sucres ajoutés, prêt à boire|Thé, feuille|Thé infusé, sans sucres ajoutés
Pomme de terre, crue|Pomme, chair sans peau, crue (aliment moyen)|Pomme, chair et peau, crue
Pâte brisée, préemballée, cuite (aliment moyen)|Pâtes fraîches farcies, cuites (aliment moyen)|Flocons d'avoine
Pâtes sèches, standard, crues|Pâtes sèches, standard, cuites, sans sel ajouté|Crème dessert, appertisée (aliment moyen)
Crème 30% MG, fluide, UHT|Sel au céleri|Sel blanc alimentaire, non iodé, non fluoré|Pizza kebab, préemballée
Sandwich grec ou kebab, pita, crudités|Boisson au soja, nature, non enrichie, préemballée|Farine d'orge
Farine de blé tendre ou froment T55 (pour pains)|Chips de maïs ou tortilla chips, nature
Chips de pommes de terre nature ou aromatisées|Tomate, chair et peau, cuite (aliment moyen)|Tomate, crue
Yaourt ou lait fermenté, aromatisé (aliment moyen)|Yaourt ou lait fermenté, nature|Boeuf, steak haché, cuit (aliment moyen)
Huile d'olive vierge extra|Soupe aux poireaux et pommes de terre|Poireau, cru|Lait demi-écrémé, UHT|Oignon, cru
Oignon, frit|Riz blanc, cuit|Pot-au-feu, préemballé|Beurre ou assimilé allégé (léger), doux (aliment moyen)
Beurre ou assimilé sans précision, doux (aliment moyen)|Bleu de Gex|Blé de Khorasan, cru|Poisson blanc en sauce
Lasagnes ou canellonis à la viande (bolognaise)|Pois cassé, sec|Soupe (aliment moyen)|Banane plantain, crue|Banane, chair crue"""
BRANDS = """OEUF|Flocons d´avoine|Huile d olive|YAOURT AU LAIT ENTIER POT VERRE|Thé, saveur pêche|Up&GO ENERGIZE CHOC
7 up 330ml|M&M'S Choco|Pomme|Riz blanc|Carré de l'Est|Estragon
NUTELLA BISCUITS 304g|Nutella|So Lait d'Amande Citron|Steak haché 15%MG|Lasagne"""


@pytest.mark.parametrize("query, first", [
    ("œuf", "Oeuf cru"), ("2 œufs", "Oeuf cru"), ("œufs durs", "Oeuf dur"),
    ("café", "Café, instantané, sans sucres ajoutés, prêt à boire"),
    ("thé", "Thé infusé, sans sucres ajoutés"), ("pommes", "Pomme, chair sans peau, crue (aliment moyen)"),
    ("pomme de 150 g", "Pomme, chair sans peau, crue (aliment moyen)"), ("banane", "Banane, chair crue"),
    ("200 g de pâtes cuites", "Pâtes sèches, standard, cuites, sans sel ajouté"),
    ("pâtes", "Pâtes sèches, standard, cuites, sans sel ajouté"), ("pâtes crues", "Pâtes sèches, standard, crues"),
    ("crème", "Crème 30% MG, fluide, UHT"), ("sel", "Sel blanc alimentaire, non iodé, non fluoré"), ("nutella", "Nutella"),
    ("un kebab", "Sandwich grec ou kebab, pita, crudités"), ("farine", "Farine de blé tendre ou froment T55 (pour pains)"),
    ("un verre de lait de soja", "Boisson au soja, nature, non enrichie, préemballée"),
    ("chips", "Chips de pommes de terre nature ou aromatisées"), ("yaourt", "Yaourt ou lait fermenté, nature"),
    ("steak haché", "Boeuf, steak haché, cuit (aliment moyen)"), ("flocons d'avoine", "Flocons d'avoine"),
    ("huile d'olive", "Huile d'olive vierge extra"), ("cuillère à soupe d'huile d'olive", "Huile d'olive vierge extra"),
    ("poireaux", "Poireau, cru"), ("oignons crus", "Oignon, cru"), ("un verre de lait", "Lait demi-écrémé, UHT"),
    ("1 litre de lait", "Lait demi-écrémé, UHT"), ("2 grands verres de lait", "Lait demi-écrémé, UHT"),
    ("un bol de riz blanc", "Riz blanc, cuit"), ("pot au feu", "Pot-au-feu, préemballé"), ("7 up", "7 up 330ml"),
    ("beurre", "Beurre ou assimilé sans précision, doux (aliment moyen)"), ("blé", "Blé de Khorasan, cru"),
    ("beurre allégé", "Beurre ou assimilé allégé (léger), doux (aliment moyen)"), ("pois", "Pois cassé, sec"),
    ("carré de l'est", "Carré de l'Est"), ("m&m's", "M&M'S Choco"),
    ("lasagne", "Lasagnes ou canellonis à la viande (bolognaise)"),   # pas les feuilles sèches, deux fois plus caloriques
])
def test_food_search_finds_the_expected_food_first(session, query, first):
    """Vrais noms de Ciqual et d'Open Food Facts (contre-relecture du 22/12) : la règle cassée se voit au premier résultat."""
    foods = [(source, name) for source, names in (("ciqual", CIQUAL), ("off", BRANDS)) for name in re.split(r"[|\n]", names)]
    session.add_all(Food(source=source, source_id=str(i), name=name, name_search=search_key(name), group="test", kcal=100)
                    for i, (source, name) in enumerate(foods))
    session.flush()
    found = [food.name for food in search_foods(session, query, 5)]
    assert found and found[0] == first, found


def test_same_name_prefers_the_product_with_a_brand(session):
    """Deux « oasis » : la fiche sans marque annonçait 139 kcal pour 100 g, quatre fois la boisson."""
    session.add_all(Food(source="off", source_id=code, name="oasis", name_search="oasis", group="test", kcal=kcal, brand=brand)
                    for code, kcal, brand in (("1", 139, None), ("2", 34, "Oasis")))
    session.flush()
    assert [food.kcal for food in search_foods(session, "un oasis", 5)] == [34, 139]


def test_purge_applies_retention(session):
    now = datetime.now(UTC)
    old_user, active_user = _user("vieux@b.fr", now - timedelta(days=800)), _user("actif@b.fr")
    session.add_all([old_user, active_user])
    session.flush()
    session.add_all([
        PredictionLog(created_at=now - timedelta(days=100), model_version="v", sex="F", age=30, weight_kg=60,
                      height_cm=165, waist_cm=75, body_fat_pct=30, latency_ms=3),
        PredictionLog(created_at=now - timedelta(days=10), model_version="v", sex="F", age=30, weight_kg=60,
                      height_cm=165, waist_cm=75, body_fat_pct=30, latency_ms=3),
        ChatEvent(created_at=now - timedelta(days=400), provider="secours", latency_ms=5),
        RefreshToken(jti="a" * 32, user_id=active_user.id, expires_at=now - timedelta(days=1)),
        RefreshToken(jti="b" * 32, user_id=active_user.id, expires_at=now + timedelta(days=1)),
    ])
    session.commit()
    expected = {"predictions": 1, "evenements_chat": 1, "jetons": 1, "comptes_inactifs": 1}
    assert purge(session, now, dry_run=True) == expected              # la simulation affichait 0 pour trois tables
    assert session.scalar(select(func.count()).select_from(PredictionLog)) == 2       # et n'a rien supprimé
    assert purge(session, now) == expected
    assert [u.email for u in session.scalars(select(User))] == ["actif@b.fr"]



def test_rgpd_register_matches_what_runs():
    """Le registre ne promet que ce qui tourne : purge lancée par init, rotation des sauvegardes à 30 jours."""
    root = Path(__file__).resolve().parents[1]
    registre = (root / "docs/rgpd/registre-des-traitements.md").read_text(encoding="utf-8")
    assert "python -m pipeline.purge" in (root / "docker-compose.yml").read_text(encoding="utf-8")
    assert "tâche planifiée" not in registre
    assert "-mmin +43200" in (root / "scripts/sauvegarde.sh").read_text(encoding="utf-8") and "30 jours" in registre

def test_extract_app_db_pseudonymizes(session):
    user = _user()
    session.add(user)
    session.flush()
    session.execute(text("INSERT INTO entree_journal (user_id, day, label, quantity_g, kcal, protein_g, carbs_g, fat_g,"
                         " created_at) VALUES (:u, :d, 'Pomme', 150, 80, 0.4, 17, 0.4, :c)"),
                    {"u": user.id, "d": date.today(), "c": datetime.now(UTC)})
    session.commit()
    exports = extract_app_db.extract(date.today() - timedelta(days=1), salt="sel-de-test")
    intake = exports["apports_quotidiens"]
    assert len(intake) == 1 and intake.loc[0, "kcal"] == 80
    assert intake.loc[0, "user_id"] == extract_app_db.pseudonymize(user.id, "sel-de-test")
    assert str(user.id) != intake.loc[0, "user_id"]
