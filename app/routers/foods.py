"""Recherche d'aliments pour le journal, et code-barres via Open Food Facts avec mise en cache en base."""
import re
from typing import Annotated

import httpx
from fastapi import APIRouter, HTTPException, Path, Query, status
from sqlalchemy import and_, case, false, func, or_, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.deps import CurrentUser, DbSession
from app.models import Food, search_key
from app.monitoring import EXTERNAL_ERRORS
from app.off_client import fetch_product
from app.schemas import FoodOut

router = APIRouter(prefix="/api/v1/foods", tags=["Aliments"])


# « 150 g », « 200g », « 1 500 g », « 12,5 g », « 1 kg » : le nombre entier, puis l'unité.
QUANTITY = re.compile(r"(?:\bde )?"   # « une pomme de 150 g » cherche « pomme », pas « pomme de »
                      r"(?<![\d.,])(?P<n>\d{1,3}(?: \d{3})+|\d+(?:[.,]\d+)?) ?(?P<unit>kg|kilos?|g(?:r|rammes?)?|ml|cl|l)\b")
# « 2 oeufs », « un grand verre de lait », « 1 litre de lait » : le nombre, le contenant et l'article. « 7 up » garde son 7.
LEADING = re.compile(r"^\W*(?:\d+\W+(?=\w{3}))?(?:(?:\w+ ){0,2}(?:verre|tasse|bol|part|tranche|morceau|carre(?! de l.est)|"
                     r"assiette|portion|poignee|paquet|canette|pinte|boule|bouteille|pot|coupe|litre|"
                     r"cuill?ere(?: a (?:soupe|cafe))?)[sx]? (?=d))?"
                     r"(?:de la|de l|de|du|des|d|la|le|les|l|une|un)?\b\W*")
# Le nom courant et le début de sa fiche Ciqual, quand elle s'appelle autrement (« pâtes » donnait des raviolis).
USUAL = {"pate": "pates seches, standard, cuites", "pate cuite": "pates seches, standard, cuites",
         "pate crue": "pates seches, standard, crues", "creme": "creme 30% mg, fluide",
         "creme fraiche": "creme 30% mg, epaisse", "riz": "riz blanc, cuit", "sel": "sel blanc",
         "kebab": "sandwich grec ou kebab", "lait de soja": "boisson au soja, nature",
         "lait d amande": "boisson a l'amande, nature", "farine": "farine de ble tendre ou froment t55",
         "chip": "chips de pommes de terre nature", "yaourt": "yaourt ou lait fermente, nature",
         "yaourt nature": "yaourt ou lait fermente, nature", "steak hache": "boeuf, steak hache, cuit",
         "steak": "boeuf, steak hache, cuit", "tomate": "tomate sans precision, crue", "carotte": "carotte, crue",
         "jambon": "jambon cuit, superieur", "baguette": "pain blanc (par ex. : baguette",
         "poulet": "poulet, filet sans peau grille",
         "lasagne": "lasagnes ou canellonis a la viande"}
PLURAL = re.compile(r"(?<=\w{4})s$|(?<=dur|cru|sec)s$|(?<=eau)x$")


def food_key(q: str) -> str:
    """Le nom cherché, sans quantité, contenant ni article : « 150 g de riz » et « un bol de riz » cherchent « riz »."""
    return LEADING.sub("", QUANTITY.sub(" ", search_key(q)).strip()).strip()


def usual_name(key: str) -> str | None:
    return USUAL.get(" ".join(PLURAL.sub("", word) for word in re.findall(r"\w+", key)))


def search_foods(session: Session, q: str, limit: int) -> list[Food]:
    # Chaque mot doit apparaître, quelle que soit la ponctuation : « riz blanc cuit » trouve « riz blanc, cuit ».
    # Mots courts ignorés, sauf s'ils sont seuls (« 7 up »), et le pluriel trouve le singulier.
    key = food_key(q)
    words = re.findall(r"\w+", key)
    if not words:
        return []
    stems = [PLURAL.sub("", w) for w in words if len(w) > 2 and not w.isdigit()] or [key]
    singular = [PLURAL.sub("", w) for w in words]
    exact, one = " ".join(words), " ".join(singular)
    known = and_(Food.source == "ciqual", Food.name_search.like(f"{usual_name(key)}%")) if usual_name(key) else false()
    # D'abord la fiche du nom courant (USUAL), puis l'aliment de base (« banane, crue » avant « banane plantain »), puis les
    # noms qui commencent par la recherche, mot entier avant préfixe (« blé » avant « bleu »), puis par son premier
    # mot ; à rang égal, Ciqual (aliments génériques) avant les produits de marque, l'aliment moyen d'abord ; la poudre, la
    # feuille sèche et l'allégé en dernier.
    plain = func.replace(func.replace(Food.name_search, ",", ""), "'", " ")   # « riz blanc cuit » vise « riz blanc, cuit »
    base = or_(*(Food.name_search.like(f"{k},%") | plain.like(f"{k} cru%") for k in {exact, one}))
    odd = or_(*(Food.name_search.like(f"%{w}%") for w in ("poudre", "moulu", "lyophilis", ", feuille", "allege")))
    starts = [plain.concat(" ").like(f"{start}%") for start in (f"{exact} ", f"{one} ", exact, one, words[0], singular[0])]
    rank = case((known, 0), (and_(base, Food.source == "ciqual", ~odd), 1), *((test, i) for i, test in enumerate(starts, 2)),
                else_=9)
    same_name = case((func.lower(Food.name) == key, 0), else_=1)   # « Nutella » avant « NUTELLA BISCUITS »
    usual = case((known, 1), (odd, 2), (Food.name_search.like("%aliment moyen%"), 0), else_=1)
    return session.scalars(select(Food).where(or_(known, and_(*(Food.name_search.like(f"%{w}%") for w in stems))))
                           .order_by(rank, case((Food.source == "ciqual", 0), else_=1), same_name, usual, Food.name,
                                     Food.brand.is_(None))   # deux « oasis » : celle qui dit sa marque d'abord
                           .limit(limit)).all()


@router.get("/search", response_model=list[FoodOut], summary="Rechercher un aliment")
def search(user: CurrentUser, session: DbSession, q: Annotated[str, Query(min_length=2, max_length=80)],
           limit: Annotated[int, Query(ge=1, le=50)] = 15):
    return search_foods(session, q, limit)


@router.get("/barcode/{code}", response_model=FoodOut, summary="Trouver un produit par code-barres")
def by_barcode(user: CurrentUser, session: DbSession, code: Annotated[str, Path(pattern=r"^\d{8,14}$")]):
    food = session.scalar(select(Food).where(Food.source == "off", Food.source_id == code))
    if food:
        return food
    try:
        with httpx.Client(headers={"User-Agent": get_settings().off_user_agent}, timeout=8) as client:
            product = fetch_product(code, client)
    except httpx.HTTPError as exc:
        EXTERNAL_ERRORS.labels("open_food_facts").inc()
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Open Food Facts indisponible, réessayez plus tard") from exc
    if not product or not product["name"] or product["kcal"] is None or not 0 <= product["kcal"] <= 900:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "produit inconnu ou sans valeurs nutritionnelles")
    nutriscore = (product["nutriscore_grade"] or "").upper()
    food = Food(source="off", source_id=code, name=product["name"][:300], brand=(product["brands"] or None),
                name_search=search_key(f"{product['name']} {product['brands'] or ''}"), group="non classé",
                nutriscore=nutriscore if nutriscore in {"A", "B", "C", "D", "E"} else None,
                **{k: product[k] for k in ("kcal", "protein_g", "carbs_g", "fat_g", "sugars_g", "fiber_g",
                                           "sat_fat_g", "salt_g")})
    session.add(food)
    session.commit()
    return food


@router.get("/{food_id}", response_model=FoodOut, summary="Détail d'un aliment")
def get_food(food_id: int, user: CurrentUser, session: DbSession):
    food = session.get(Food, food_id)
    if food is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "aliment inconnu")
    return food
