"""Parcours de bout en bout : la vraie interface dans Chrome, contre la vraie API et la base de test.

Les défauts corrigés ici ne se voyaient qu'en utilisant l'application : une saisie effacée, une pesée écrasée, un écran vide.
"""
import os
import re
import threading
import time
from datetime import date, datetime, timedelta

import pytest
import uvicorn
from playwright.sync_api import Error, expect, sync_playwright

from app.deps import limiter
from app.main import app

PASSWORD = "motdepasse-solide-42"
PROFILE = {"sex": "F", "birth_year": 1992, "height_cm": 166, "activity": "actif", "goal": "perte", "target_weight_kg": 62}
TODAY, YESTERDAY = date.today(), date.today() - timedelta(days=1)


@pytest.fixture(scope="module")
def url():
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=0, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while thread.is_alive() and not server.started:
        time.sleep(0.05)
    assert server.started, "l'application ne démarre pas"
    yield f"http://127.0.0.1:{server.servers[0].sockets[0].getsockname()[1]}"
    server.should_exit = True
    thread.join(10)


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as playwright:
        try:
            chrome = playwright.chromium.launch(channel="chrome")
        except Error:
            if os.getenv("CI"):   # en CI, Chrome est présent : un test sauté y passerait inaperçu
                raise
            pytest.skip("Chrome n'est pas installé")
        yield chrome
        chrome.close()


@pytest.fixture()
def page(browser, request):
    limiter.reset()
    context = browser.new_context(viewport={"width": 1280, "height": 900}, locale="fr-FR",
                                  timezone_id=getattr(request, "param", "Europe/Paris"))
    page, errors = context.new_page(), []
    page.set_default_timeout(8000)
    page.on("pageerror", lambda error: errors.append(str(error)))
    yield page
    context.close()
    assert not errors


@pytest.fixture()
def signed_in(page, url):
    """Ouvre l'application avec un compte neuf, un profil et des pesées ; renvoie de quoi interroger l'API."""
    def open_app(email, weights=None, profile=PROFILE):
        tokens = page.request.post(f"{url}/api/v1/auth/register",
                                   data={"email": email, "password": PASSWORD, "health_consent": True}).json()
        headers = {"Authorization": f"Bearer {tokens['access_token']}"}
        if profile:
            page.request.put(f"{url}/api/v1/me/profile", headers=headers, data=profile)
        for day, weight in (weights or {}).items():
            measure = weight if isinstance(weight, dict) else {"weight_kg": weight}
            page.request.post(f"{url}/api/v1/me/measurements", headers=headers, data={"day": str(day), **measure})
        page.goto(url)
        page.evaluate("token => sessionStorage.setItem('np_refresh', token)", tokens["refresh_token"])
        page.reload()
        page.wait_for_selector("#app-view:not([hidden])")
        saved = f"{url}/api/v1/me/measurements"
        return lambda key="weight_kg": {m["day"]: m[key] for m in page.request.get(saved, headers=headers).json()}
    return open_app


def weight_field(page):
    return page.locator("#weight-form [name=weight_kg]")


def hold(page, url):
    """Retient les requêtes vers cette adresse ; chaque appel de la fonction renvoyée en rend une, à laisser passer ou non."""
    held = []
    page.route(url, lambda route: held.append(route))

    def next_one():
        for _ in range(250):
            if held:
                return held.pop(0)
            page.wait_for_timeout(20)
        pytest.fail(f"aucune requête vers {url}")
    return next_one


def test_a_new_user_is_led_to_the_first_summary(page, url):
    page.goto(url)
    page.click("#toggle-auth")
    page.fill("#register-email", "parcours@test.fr")
    page.fill("#register-password", PASSWORD)
    page.check("#register-consent")
    page.click("#register-form button[type=submit]")
    expect(page.locator("#bilan-empty h2")).to_have_text("Étape 1 sur 2 : votre profil")
    page.check("#profile-form [name=sex][value=F]")
    page.fill("#profile-form [name=birth_year]", "1992")
    page.fill("#profile-form [name=height_cm]", "166")
    page.click("#profile-form button[type=submit]")
    expect(page.locator("#view-journal")).to_be_visible()
    page.click("[data-view=bilan]")
    expect(page.locator("#bilan-empty h2")).to_have_text("Étape 2 sur 2 : votre poids du jour")
    expect(page.locator("#profile-form")).to_be_hidden()
    page.click("#to-journal a")
    weight_field(page).fill("70.2")
    page.click("#weight-form button")
    # la première pesée mène au bilan : un chiffre, ce qu'il faut faire, et pas de courbe d'un seul point
    expect(page.locator("#expenditure-value")).to_have_text(re.compile(r"\d"))
    expect(page.locator("#first-days")).to_be_visible()
    expect(page.locator(".hero-chart")).to_be_hidden()
    expect(page.locator("#chart-weight")).to_be_hidden()
    expect(page.locator("#bilan-title")).to_be_focused()
    page.set_viewport_size({"width": 320, "height": 800})
    assert page.evaluate("document.documentElement.scrollWidth") <= 320


def test_a_week_of_weighings_draws_the_curve(page, signed_in):
    signed_in("semaine@test.fr", {TODAY - timedelta(days=d): 70 + d / 10 for d in range(8)})
    expect(page.locator(".hero-chart")).to_be_visible()
    expect(page.locator("#first-days")).to_be_hidden()
    dates = [t for t in page.locator("#chart-expenditure .axis text").all_text_contents() if re.search("[a-zéû]", t)]
    assert len(dates) == len(set(dates)) == 5
    # une seule pesée, même ancienne, ne fait pas une courbe
    page.route("**/api/v1/coach/summary", lambda route: route.fulfill(json=_one_point(route.fetch().json())))
    page.click("[data-view=bilan]")
    expect(page.locator("#first-days")).to_be_visible()


def _one_point(summary):
    first, *others = summary["historique"]
    return {**summary, "historique": [first, *({**p, "poids": None} for p in others)]}


def test_an_eating_disorder_gets_no_daily_instruction(page, signed_in):
    """« Pesez-vous chaque matin » : jamais avec un antécédent de trouble alimentaire."""
    signed_in("tca-parcours@test.fr", {TODAY: 60}, {**PROFILE, "conditions": ["tca"]})
    expect(page.locator("#expenditure-value")).to_have_text(re.compile(r"\d"))
    expect(page.locator("#first-days")).to_be_hidden()


def test_the_first_chart_never_repeats_a_date(page, signed_in):
    signed_in("deuxjours@test.fr", {TODAY: 80, YESTERDAY: 81.2})
    expect(page.locator("#expenditure-value")).to_have_text(re.compile(r"\d"))
    expect(page.locator(".hero-chart")).to_be_hidden()   # moins de sept jours : pas encore de courbe de dépense
    axis = page.locator("#chart-weight .axis text").all_text_contents()
    assert len(axis) == len(set(axis)) > 2, axis


def test_typing_survives_a_slow_load_but_stays_on_its_day(page, signed_in):
    weights = signed_in("saisie@test.fr", {TODAY: 80, YESTERDAY: 81.2})

    def slow(route):
        time.sleep(0.6)
        route.continue_()

    page.route("**/api/v1/me/measurements?days=730", slow)
    page.click("[data-view=journal]")
    weight_field(page).fill("79.5")
    expect(page.locator("#weight-form button")).to_have_text("Mettre à jour la pesée")   # la réponse est arrivée
    expect(weight_field(page)).to_have_value("79.5")
    page.fill("#journal-day", str(YESTERDAY))
    expect(weight_field(page)).to_have_value("81.2")                                    # pas la saisie d'aujourd'hui
    page.unroute("**/api/v1/me/measurements?days=730")
    page.fill("#journal-day", str(TODAY))
    expect(weight_field(page)).to_have_value("80")
    weight_field(page).fill("79.5")
    sent = []
    page.on("request", lambda request: sent.append(request.url) if request.method == "POST" else None)
    page.dblclick("#weight-form button")                                                # un double clic n'envoie qu'une pesée
    expect(page.locator("#toast")).to_have_text("Pesée enregistrée")
    expect(page.locator("#meals-target")).to_contain_text("Objectif du jour")
    expect(page.locator("#weight-error")).to_be_empty()
    assert weights() == {str(TODAY): 79.5, str(YESTERDAY): 81.2} and len(sent) == 1


def test_the_morning_weighing_never_replaces_yesterday(page, signed_in):
    """Onglet resté ouvert la nuit : le Journal gardait la date de la veille, et la pesée du matin remplaçait celle d'hier."""
    page.clock.set_fixed_time(datetime.combine(YESTERDAY, datetime.min.time().replace(hour=8)))
    weights = signed_in("matin@test.fr", {YESTERDAY: 70})
    page.click("[data-view=journal]")
    expect(weight_field(page)).to_have_value("70")
    page.clock.set_fixed_time(datetime.combine(TODAY, datetime.min.time().replace(hour=8)))
    page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    expect(page.locator("#journal-day")).to_have_value(str(TODAY))
    expect(weight_field(page)).to_have_value("")
    weight_field(page).fill("69.6")
    page.click("#weight-form button")
    expect(page.locator("#toast")).to_have_text("Pesée enregistrée")
    assert weights() == {str(YESTERDAY): 70, str(TODAY): 69.6}


def test_an_outage_is_said_plainly_and_nothing_is_lost(page, signed_in):
    signed_in("panne@test.fr", {TODAY: 70})
    page.click("[data-view=coach]")
    page.route("**/api/v1/**", lambda route: route.abort())
    page.fill("#chat-input", "Quelle est ma dépense ?")
    page.click("#chat-form button")
    expect(page.locator("#chat-log li").last).to_contain_text("ne répond pas")
    expect(page.locator("#chat-input")).to_have_value("Quelle est ma dépense ?")
    page.click("[data-view=journal]")
    expect(page.locator("#toast")).to_contain_text("ne répond pas")
    page.unroute("**/api/v1/**")
    page.click("[data-view=journal]")                                                   # un nouveau clic relance la vue
    expect(weight_field(page)).to_have_value("70")
    # un service qui redémarre ne déconnecte pas ; un bilan en erreur ne vide pas le Journal
    page.route("**/api/v1/auth/refresh", lambda route: route.fulfill(status=503, json={"detail": "base indisponible"}))
    page.reload()
    expect(page.locator("#login-error")).to_contain_text("Votre session est gardée")
    page.unroute("**/api/v1/auth/refresh")
    page.route("**/api/v1/coach/summary", lambda route: route.fulfill(status=500, json={"detail": "erreur interne"}))
    page.reload()
    expect(weight_field(page)).to_have_value("70")


def test_a_failing_profile_never_shows_an_empty_form(page, signed_in):
    """L'enregistrer aurait effacé les antécédents, et les protections du coach avec eux."""
    page.route("**/api/v1/me/profile", lambda route: route.fulfill(status=500, json={"detail": "erreur interne"}))
    signed_in("profil@test.fr", profile={**PROFILE, "conditions": ["renale"]})
    expect(page.locator("#toast")).to_have_text("Erreur interne.")
    expect(page.locator("#profile-form")).to_be_hidden()


def test_the_account_form_waits_for_the_profile(page, signed_in):
    """Vide pendant la lecture, ou après son échec, il aurait effacé les antécédents une fois enregistré."""
    signed_in("compte@test.fr", {TODAY: 70}, {**PROFILE, "conditions": ["renale"]})
    release = hold(page, "**/api/v1/me/profile")
    page.click("[data-view=compte]")
    expect(page.locator("#account-email")).to_contain_text("compte@test.fr")
    expect(page.locator("#profile-form")).to_be_hidden()
    release().continue_()
    expect(page.locator("#profile-form")).to_be_visible()
    expect(page.locator("#profile-form [value=renale]")).to_be_checked()
    page.unroute("**/api/v1/me/profile")
    page.route("**/api/v1/me/profile", lambda route: route.fulfill(status=500, json={"detail": "erreur interne"}))
    page.click("[data-view=compte]")
    expect(page.locator("#toast")).to_have_text("Erreur interne.")
    expect(page.locator("#profile-form")).to_be_hidden()


def test_a_late_summary_leaves_the_account_form_in_place(page, signed_in):
    signed_in("tard@test.fr")
    expect(page.locator("#to-journal")).to_be_visible()
    release = hold(page, "**/api/v1/coach/summary")
    page.click("[data-view=bilan]")
    page.click("[data-view=compte]")
    expect(page.locator("#profile-form")).to_be_visible()
    with page.expect_response("**/api/v1/me/profile"):   # la suite du bilan, arrivée trop tard
        release().continue_()
    page.wait_for_timeout(100)
    expect(page.locator("#profile-form")).to_be_visible()


def test_two_days_can_be_weighed_while_the_first_is_being_sent(page, signed_in):
    weights = signed_in("deux@test.fr", {TODAY: 80, YESTERDAY: 81.2})
    page.click("[data-view=journal]")
    expect(weight_field(page)).to_have_value("80")
    release = hold(page, "**/api/v1/me/measurements")
    weight_field(page).fill("79.5")
    page.click("#weight-form button")
    page.fill("#weight-form [name=waist_cm]", "90")
    page.fill("#journal-day", str(YESTERDAY))
    expect(weight_field(page)).to_have_value("81.2")
    weight_field(page).fill("82")
    page.click("#weight-form button")
    release().continue_()
    expect(page.locator("#toast")).to_have_text("Pesée enregistrée")
    expect(weight_field(page)).to_have_value("82")
    with page.expect_response("**/api/v1/me/measurements"):
        release().continue_()
    assert weights() == {str(TODAY): 79.5, str(YESTERDAY): 82}


def test_a_day_that_does_not_load_never_shows_the_weight_of_another(page, signed_in):
    weights = signed_in("autrejour@test.fr", {TODAY: 80, YESTERDAY: 81.2})
    page.click("[data-view=journal]")
    expect(weight_field(page)).to_have_value("80")
    page.route("**/api/v1/**", lambda route: route.abort())
    weight_field(page).fill("79")
    page.click("#weight-form button")
    expect(page.locator("#weight-error")).to_contain_text("ne répond pas")
    page.fill("#journal-day", str(YESTERDAY))
    expect(weight_field(page)).to_have_value("")
    expect(page.locator("#weight-error")).to_be_empty()   # l'erreur était celle de l'autre jour
    page.unroute("**/api/v1/**")
    page.click("#weight-form button")                     # champ vide : le navigateur refuse l'envoi
    assert weights() == {str(TODAY): 80, str(YESTERDAY): 81.2}


def test_a_weighing_sent_before_the_journal_is_loaded_keeps_the_waist(page, signed_in):
    saved = signed_in("taille@test.fr", {TODAY: {"weight_kg": 80, "waist_cm": 90}})
    release = hold(page, "**/api/v1/me/measurements?days=730")
    page.click("[data-view=journal]")
    weight_field(page).fill("79.5")
    page.click("#weight-form button")
    release().continue_()
    release().continue_()
    expect(page.locator("#toast")).to_have_text("Pesée enregistrée")
    assert saved() == {str(TODAY): 79.5} and saved("waist_cm") == {str(TODAY): 90}


def test_a_tab_left_on_screen_all_night_follows_the_day(page, signed_in):
    """Sans être masqué, l'onglet ne reçoit pas visibilitychange : le premier geste dans le Journal suffit."""
    page.clock.set_fixed_time(datetime.combine(YESTERDAY, datetime.min.time().replace(hour=8)))
    weights = signed_in("nuit@test.fr", {YESTERDAY: 70})
    page.click("[data-view=journal]")
    expect(weight_field(page)).to_have_value("70")
    page.clock.set_fixed_time(datetime.combine(TODAY, datetime.min.time().replace(hour=8)))
    weight_field(page).click()
    expect(page.locator("#journal-day")).to_have_value(str(TODAY))
    weight_field(page).press_sequentially("69.6")
    page.click("#weight-form button")
    expect(page.locator("#toast")).to_have_text("Pesée enregistrée")
    assert weights() == {str(YESTERDAY): 70, str(TODAY): 69.6}


def test_coming_back_to_the_tab_the_same_day_moves_nothing(page, signed_in):
    signed_in("retour@test.fr", {TODAY: 70})
    page.click("[data-view=journal]")
    expect(weight_field(page)).to_have_value("70")
    page.focus("#weight-form button")
    calls = []
    page.on("request", lambda request: calls.append(request.url))
    page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    page.wait_for_timeout(200)
    assert not calls
    # au retour depuis la documentation, le navigateur ne remet pas une ancienne date
    assert page.get_attribute("#journal-day", "autocomplete") == "off"


def test_a_weighing_that_fails_is_said_wherever_the_user_is(page, signed_in):
    signed_in("echec@test.fr", {TODAY: 70})
    page.click("[data-view=journal]")
    expect(weight_field(page)).to_have_value("70")
    release = hold(page, "**/api/v1/me/measurements")
    weight_field(page).fill("69")
    page.click("#weight-form button")
    page.click("[data-view=coach]")
    release().abort()
    expect(page.locator("#toast")).to_contain_text("non enregistrée")


@pytest.mark.parametrize("view", ["bilan", "coach"])
def test_the_first_weighing_never_pulls_the_user_away(page, signed_in, view):
    signed_in(f"premiere-{view}@test.fr")
    page.click("#to-journal a")
    weight_field(page).fill("70")
    release = hold(page, "**/api/v1/me/measurements")
    page.click("#weight-form button")
    if view == "coach":
        page.click("[data-view=coach]")
        page.fill("#chat-input", "Combien de ")
    else:
        with page.expect_response("**/api/v1/me/profile"):   # le bilan s'est affiché, encore sans pesée
            page.click("[data-view=bilan]")
    release().continue_()
    expect(page.locator("#toast")).to_have_text("Pesée enregistrée")
    if view == "bilan":
        expect(page.locator("#expenditure-value")).to_have_text(re.compile(r"\d"))
    else:
        page.wait_for_timeout(200)
        expect(page.locator("#chat-input")).to_be_visible()


def test_the_last_food_search_wins_and_a_double_click_adds_once(page, signed_in):
    signed_in("aliments@test.fr", {TODAY: 70})
    page.click("[data-view=journal]")
    release = hold(page, "**/api/v1/foods/barcode/**")
    page.fill("#barcode", "3017620422003")
    page.click("#barcode-form button")
    page.route("**/api/v1/foods/search**", lambda route: route.fulfill(json=[
        {"id": 1, "name": "Riz blanc, cuit", "source": "ciqual", "brand": None, "nutriscore": None,
         "kcal": 130, "protein_g": 2.7, "carbs_g": 28, "fat_g": 0.3}]))
    page.fill("#food-query", "riz")
    page.click("#food-search-form button")
    expect(page.locator("#food-results")).to_contain_text("Riz blanc, cuit")
    release().fulfill(status=503, json={"detail": "Open Food Facts indisponible"})
    page.wait_for_timeout(150)
    expect(page.locator("#food-results")).to_contain_text("Riz blanc, cuit")
    sent = []
    page.route("**/api/v1/me/meals", lambda route: (sent.append(route), route.fulfill(status=201, json={})))
    page.dblclick("#food-results button")
    expect(page.locator("#toast")).to_contain_text("ajouté")
    assert len(sent) == 1


def test_the_summary_does_not_depend_on_the_account_address(page, signed_in):
    page.route("**/api/v1/me", lambda route: route.fulfill(status=500, json={"detail": "erreur interne"}))
    signed_in("adresse@test.fr", {TODAY: 70})
    expect(page.locator("#expenditure-value")).to_have_text(re.compile(r"\d"))


def test_signing_out_from_the_account_page_starts_the_next_account_at_the_beginning(page, signed_in):
    signed_in("depart@test.fr", {TODAY: 70})
    page.click("[data-view=compte]")
    page.click("#logout-btn")
    page.wait_for_selector("#login-form")
    assert "#compte" not in page.url


@pytest.mark.parametrize("page", ["America/Martinique"], indirect=True)
def test_dates_are_those_of_the_user(page, signed_in):
    """« 2026-12-22 » se lit à minuit UTC : aux Antilles, toutes les dates du bilan reculaient d'un jour."""
    signed_in("antilles@test.fr", {TODAY - timedelta(days=d): 70 for d in range(8)})
    label = f"new Date('{TODAY}T12:00').toLocaleDateString('fr-FR', {{day: 'numeric', month: 'short'}})"
    expect(page.locator("#weight-body tr").first).to_contain_text(page.evaluate(label))


def test_a_long_answer_does_not_block_the_chat(page, signed_in):
    signed_in("longue@test.fr", {TODAY: 70})
    asked = []

    def answer(route):
        asked.append(route.request.post_data_json)
        route.fulfill(json={"answer": "a" * 2080, "mode": "secours", "sources": [], "note": None, "disclaimer": "",
                            "modele": None})

    page.route("**/api/v1/chat", answer)
    page.click("[data-view=coach]")
    for count in (1, 2):
        page.fill("#chat-input", "Combien de sel par jour ?")
        page.click("#chat-form button")
        expect(page.locator("#chat-log .from-coach .meta").nth(2 * count - 2)).to_be_attached()
    assert max(len(turn["content"]) for turn in asked[1]["history"]) <= 2000


def test_a_message_stays_readable_on_a_small_phone(page, signed_in):
    signed_in("petit@test.fr", {TODAY: 70})
    page.set_viewport_size({"width": 320, "height": 640})
    page.route("**/api/v1/**", lambda route: route.abort())
    page.click("[data-view=journal]")
    expect(page.locator("#toast")).to_contain_text("ne répond pas")
    assert page.locator("#toast").bounding_box()["width"] > 260
