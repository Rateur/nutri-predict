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
    while not server.started:
        time.sleep(0.05)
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
def page(browser):
    limiter.reset()
    context = browser.new_context(viewport={"width": 1280, "height": 900}, locale="fr-FR", timezone_id="Europe/Paris")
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
            page.request.post(f"{url}/api/v1/me/measurements", headers=headers, data={"day": str(day), "weight_kg": weight})
        page.goto(url)
        page.evaluate("token => sessionStorage.setItem('np_refresh', token)", tokens["refresh_token"])
        page.reload()
        page.wait_for_selector("#app-view:not([hidden])")
        saved = f"{url}/api/v1/me/measurements"
        return lambda: {m["day"]: m["weight_kg"] for m in page.request.get(saved, headers=headers).json()}
    return open_app


def weight_field(page):
    return page.locator("#weight-form [name=weight_kg]")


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
