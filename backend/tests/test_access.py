"""Who gets in, and what each person may do. Most of these tests try something forbidden."""

import json
import os
import re
import sqlite3
import ssl
import time
import urllib.error
import urllib.request
import zipfile
from contextlib import closing, contextmanager
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.orm import Session
from starlette.websockets import WebSocketDisconnect

from app.access import accounts, door
from app.access.door import Porch, certificate
from app.access.passwords import matches, scramble
from app.access.rules import RULES
from app.main import create_app
from app.models import LOCAL_TABLES, AccessEvent, SignIn, utc_now
from tests.fakes import DASHBOARD, FakeSpeech

PASSWORD = "mlima-kenya-5199"
OTHER = "ziwa-victoria-1133"
WIFI = "https://192.168.1.5:8443"
PAGE = {"origin": WIFI}


@pytest.fixture
def church(client, service):
    return service.split("/services/")[0]


@pytest.fixture
def owner(client, church):
    """The browser on this computer, signed in as the owner."""
    data = {"name": "Lyn", "username": "Lyn", "password": PASSWORD}
    assert client.put("/api/session/owner", json=data).status_code == 201
    return client


@pytest.fixture
def browser(client, settings):
    """Makes another browser, over the Wi-Fi or on this computer."""
    settings.dashboard_dir.mkdir(exist_ok=True)
    (settings.dashboard_dir / "index.html").write_text("<p>The dashboard</p>")

    def make(away=True, address="192.168.1.77"):
        app = Porch(client.app, settings.dashboard_dir) if away else client.app
        return TestClient(
            app,
            base_url=WIFI if away else "http://localhost",
            headers=PAGE if away else {},
            client=(address, 5000),
        )

    return make


@pytest.fixture
def person(owner, church, browser):
    """Adds somebody to the church, and signs them in on their own browser."""

    def make(role, away=True, church=church, username=None):
        username = username or f"a-{role}"
        data = {"name": role.title(), "username": username, "password": OTHER, "role": role}
        assert owner.put(f"{church}/people", json=data).status_code == 201
        theirs = browser(away)
        assert sign_in(theirs, username, OTHER).status_code == 200
        return theirs

    return make


@pytest.fixture
def phone(owner, church, browser, monkeypatch):
    monkeypatch.setattr(door.Door, "is_open", True)
    monkeypatch.setattr(door, "addresses", lambda: ["192.168.1.5"])

    def make(role="remote"):
        code = owner.put(f"{church}/phones", json={"name": "Amani", "role": role}).json()["code"]
        theirs = browser()
        assert theirs.put("/api/session/phone", json={"code": code}).status_code == 200
        return theirs

    return make


def sign_in(browser, username, password):
    return browser.put("/api/session", json={"username": username, "password": password})


def second_church(owner):
    created = owner.post("/api/churches", json={"name": "Upendo"}).json()
    return f"/api/churches/{created['id']}"


def approved(client, service, passage="John 3:16"):
    found = client.post(f"{service}/scripture", json={"passage": passage}).json()
    seen = f"{found['label']} {found['translation']}"
    client.patch(f"{service}/scripture/{found['id']}", json={"status": "approved", "seen": seen})
    return found["id"]


# The list of rules


def every_address(app):
    for path, methods in app.openapi()["paths"].items():
        for method in methods:
            yield f"{method.upper()} {path}"


def test_every_address_has_a_rule_and_every_rule_an_address(client):
    live = {rule for rule in RULES if rule.startswith("WS ")}
    assert set(every_address(client.app)) == set(RULES) - live
    assert len(live) == 3


def fill(path, service):
    church_id, service_id = re.findall(r"[0-9a-f-]{36}", service)
    path = path.replace("{church_id}", church_id).replace("{service_id}", service_id)
    path = path.replace("{kind}", "logo" if "images" in path else "pdf")
    return re.sub(r"\{[a-z]+_id\}", "00000000-0000-0000-0000-000000000000", path).replace(
        "{name}", "x"
    )


def refused_addresses(browser, service):
    """Asks for everything, and returns what was not allowed."""
    refused = set()
    for address in RULES:
        method, path = address.split(" ")
        if method == "WS" or path.startswith("/api/session"):
            continue
        answer = browser.request(method, fill(path, service), json={})
        if answer.status_code in (401, 403):
            refused.add(address)
    return refused


def normal(rules):
    return {r for r in rules if not r.startswith("WS ") and "/api/session" not in r}


def test_without_signing_in_nothing_is_given(owner, service, browser):
    everything = normal(RULES) - {"GET /api/health"}
    assert refused_addresses(browser(), service) == everything
    # Here, only the slide's pictures are open, because OBS cannot sign in.
    pictures = {rule for rule in RULES if RULES[rule].open_here}
    assert refused_addresses(browser(away=False), service) == everything - pictures


@pytest.mark.parametrize("role", ["operator", "pastor", "admin"])
@pytest.mark.parametrize("away", [True, False])
def test_each_person_can_use_only_what_their_role_allows(person, service, role, away):
    levels = accounts.LEVELS
    expected = {
        address
        for address, rule in RULES.items()
        if (rule.need and levels.index(rule.need) > levels.index(role)) or (away and rule.here_only)
    }
    assert refused_addresses(person(role, away), service) == normal(expected)


@pytest.mark.parametrize("role", ["remote", "approver"])
def test_a_phone_can_use_only_what_was_chosen(phone, service, role):
    levels = accounts.LEVELS
    expected = {
        address
        for address, rule in RULES.items()
        if rule.here_only or (rule.need and levels.index(rule.need) > levels.index(role))
    }
    assert refused_addresses(phone(role), service) == normal(expected)


def test_an_address_without_a_rule_is_refused(owner, monkeypatch):
    monkeypatch.delitem(RULES, "GET /api/bibles")
    assert owner.get("/api/bibles").status_code == 403


# Signing in


def test_before_sign_in_is_turned_on_everything_works_here_and_nothing_over_the_wifi(
    client, church, browser
):
    here = client.get("/api/session").json()
    assert (here["sign_in_on"], here["owner"], here["away"]) == (False, True, False)
    assert browser().get("/api/churches").status_code == 401
    data = {"name": "Thief", "username": "thief", "password": PASSWORD}
    assert browser().put("/api/session/owner", json=data).status_code == 403
    assert client.put("/api/network", json={"on": True}).status_code == 409


def test_the_first_account_turns_sign_in_on(owner, browser):
    assert owner.get("/api/session").json()["name"] == "Lyn"
    stranger = browser(away=False)
    assert stranger.get("/api/churches").status_code == 401
    data = {"name": "Second", "username": "second", "password": OTHER}
    assert stranger.put("/api/session/owner", json=data).status_code == 409
    assert sign_in(stranger, "lyn", "wrong-password").status_code == 401
    assert sign_in(stranger, " LYN ", PASSWORD).status_code == 200
    assert len(stranger.get("/api/churches").json()) == 1


def test_signing_out_ends_it_also_for_a_copied_cookie(owner):
    token = owner.cookies["sautinexa"]
    assert owner.delete("/api/session").json()["signed_in"] is False
    owner.cookies.set("sautinexa", token)
    assert owner.get("/api/churches").status_code == 401


def test_the_cookie_is_kept_from_scripts_and_other_websites(owner, browser):
    answer = sign_in(browser(), "lyn", PASSWORD).headers["set-cookie"]
    assert answer.startswith("__Host-sautinexa=")
    assert all(word in answer for word in ("HttpOnly", "Secure", "SameSite=strict", "Path=/"))


def test_a_cookie_from_here_does_not_work_over_the_wifi(owner, browser):
    away = browser()
    away.cookies.set("sautinexa", owner.cookies["sautinexa"])
    assert away.get("/api/churches").status_code == 401


def test_a_sign_in_ends_after_a_while(owner, person):
    away = person("operator")
    with Session(owner.app.state.engine) as session:
        kept = {one.expires_at - one.created_at for one in session.scalars(select(SignIn))}
        assert max(kept) > timedelta(days=29) and min(kept) < timedelta(days=2)
        session.execute(text("UPDATE sign_ins SET expires_at = '2020-01-01 00:00:00.000000'"))
        session.commit()
    assert away.get("/api/churches").status_code == 401
    assert owner.get("/api/churches").status_code == 401


def test_using_sautinexa_rarely_writes_to_the_database(owner):
    """Because cloud sync takes each change as work, and wakes the online database."""
    with closing(sqlite3.connect(owner.app.state.engine.url.database)) as watcher:
        before = watcher.execute("PRAGMA data_version").fetchone()
        for _ in range(3):
            owner.get("/api/churches")
            owner.get("/api/session")
        assert watcher.execute("PRAGMA data_version").fetchone() == before


def test_a_browser_in_use_stays_signed_in(owner):
    with Session(owner.app.state.engine) as session:
        one = session.scalar(select(SignIn))
        one.last_used_at = utc_now() - timedelta(days=20)
        one.expires_at = one.last_used_at + timedelta(days=30)
        session.commit()
    owner.get("/api/churches")
    with Session(owner.app.state.engine) as session:
        assert session.scalar(select(SignIn)).expires_at > utc_now() + timedelta(days=29)


def test_guessing_is_stopped_but_not_for_the_operator(owner, browser):
    thief = browser()
    answers = [sign_in(thief, "lyn", f"guess-number-{n}").status_code for n in range(10)]
    assert answers == [401] * 8 + [429] * 2
    assert sign_in(thief, "lyn", PASSWORD).status_code == 429
    # Another phone cannot go on with the same name.
    assert sign_in(browser(address="192.168.1.78"), "lyn", PASSWORD).status_code == 429
    assert sign_in(browser(away=False), "lyn", PASSWORD).status_code == 200


def test_guessing_phone_codes_is_stopped(owner, browser):
    thief = browser()
    answers = [
        thief.put("/api/session/phone", json={"code": f"AAAA-AAA{n}"}).status_code
        for n in range(2, 12)
    ]
    assert answers == [409] * 8 + [429] * 2


def test_passwords_are_scrambled():
    saved = scramble(PASSWORD)
    assert PASSWORD not in saved and scramble(PASSWORD) != saved
    assert matches(PASSWORD, saved) and not matches(PASSWORD + " ", saved)


@pytest.mark.parametrize("password", ["short", "aaaaaaaaaaaa", "my-name-is-lyn"])
def test_weak_passwords_are_refused(client, church, password):
    data = {"name": "Lyn", "username": "lyn", "password": password}
    assert client.put("/api/session/owner", json=data).status_code == 422


def test_a_new_password_ends_the_other_sign_ins(owner, person):
    theirs = person("operator")
    data = {"current": "wrong-password", "new": "mto-tana-2264"}
    assert theirs.put("/api/session/password", json=data).status_code == 409
    data["current"] = OTHER
    assert theirs.put("/api/session/password", json=data).status_code == 204
    assert theirs.get("/api/churches").status_code == 200


def test_an_administrator_can_set_a_new_password(person, church):
    theirs, admin = person("operator"), person("admin")
    found = next(p for p in admin.get(f"{church}/people").json() if p["role"] == "operator")
    path = f"{church}/people/{found['id']}"
    assert admin.patch(path, json={"password": "mto-tana-2264"}).status_code == 200
    assert theirs.get("/api/churches").status_code == 401
    assert sign_in(theirs, "a-operator", "mto-tana-2264").status_code == 200


# One church never sees another


def test_people_see_only_their_own_church(owner, person, church, service):
    other = second_church(owner)
    theirs = person("admin", church=other, username="upendo-admin")
    assert [c["name"] for c in theirs.get("/api/churches").json()] == ["Upendo"]
    for path in ("services", "people", "campuses", "sermons", "phones", "screen", "cloud"):
        assert theirs.get(f"{church}/{path}").status_code == 404
    assert theirs.get(f"{service}/transcript").status_code == 404
    # Nor by naming a service of one church inside the other.
    assert theirs.get(f"{other}/services/{service.split('/')[-1]}/transcript").status_code == 404
    with pytest.raises(WebSocketDisconnect):
        with theirs.websocket_connect(
            f"wss://192.168.1.5:8443{church}/screen/live?view=operator"
        ) as socket:
            socket.receive_json()


def test_an_administrator_cannot_reach_another_church_through_a_person(owner, person, church):
    other = second_church(owner)
    admin = person("admin")
    person("operator", username="shared")
    data = {"name": "x", "username": "shared", "role": "operator"}
    assert admin.put(f"{church}/people", json=data).status_code == 409
    assert owner.put(f"{other}/people", json=data).status_code == 201

    everyone = {p["username"]: p for p in admin.get(f"{church}/people").json()}
    assert not everyone["shared"]["can_set_password"] and not everyone["lyn"]["can_set_password"]
    path = f"{church}/people/{everyone['shared']['id']}"
    assert admin.patch(path, json={"password": "new-password-77"}).status_code == 403
    lyn = f"{church}/people/{everyone['lyn']['id']}"
    assert admin.patch(lyn, json={"password": "new-password-77"}).status_code == 404
    assert admin.delete(lyn).status_code == 404

    # Leaving one church keeps the account for the other.
    assert admin.delete(path).status_code == 204
    assert [p["username"] for p in owner.get(f"{other}/people").json()] == ["lyn", "shared"]


def test_removing_a_person_signs_them_out(owner, person, church):
    theirs = person("operator")
    found = next(p for p in owner.get(f"{church}/people").json() if p["role"] == "operator")
    owner.patch(f"{church}/people/{found['id']}", json={"role": "admin"})
    assert theirs.get(f"{church}/people").status_code == 200
    assert owner.delete(f"{church}/people/{found['id']}").status_code == 204
    assert theirs.get("/api/churches").status_code == 401
    assert sign_in(theirs, "a-operator", OTHER).status_code == 401


# Phones


def test_a_phone_sees_approved_passages_without_the_sermon(owner, phone, service):
    detection = approved(owner, service)
    owner.post(f"{service}/scripture", json={"passage": "Romans 8:28"})
    mine = phone()
    seen = mine.get(f"{service}/scripture").json()
    assert [one["label"] for one in seen] == ["John 3:16"] and seen[0]["heard"] == ""
    assert mine.put(f"{service}/scripture/{detection}/projection").status_code == 204
    church = service.split("/services/")[0]
    state = mine.get(f"{church}/screen").json()
    assert state["slide"]["label"] == "John 3:16"
    change = {"action": "clear", "version": state["version"]}
    assert mine.patch(f"{church}/screen", json=change).status_code == 204
    assert mine.get(f"{church}/screen").json()["slide"] is None


def test_a_phone_that_may_approve_sees_what_is_waiting(owner, phone, service):
    owner.post(f"{service}/scripture", json={"passage": "Romans 8:28"})
    assert phone("approver").get(f"{service}/scripture").json()[0]["heard"] == "Romans 8:28"


def test_a_phone_code_works_once_and_not_for_long(owner, church, phone, browser, monkeypatch):
    invite = {"name": "Amani", "role": "remote"}
    phone()
    made = owner.put(f"{church}/phones", json=invite).json()
    assert made["links"][0]["address"] == f"https://192.168.1.5:{owner.app.state.door.port}/remote"
    assert made["links"][0]["square"].startswith("data:image/svg+xml")
    use = {"code": made["code"].lower().replace("-", " ")}
    assert browser().put("/api/session/phone", json=use).status_code == 200
    assert browser().put("/api/session/phone", json=use).status_code == 409

    late = owner.put(f"{church}/phones", json=invite).json()["code"]
    now = utc_now()
    monkeypatch.setattr(accounts, "utc_now", lambda: now + timedelta(minutes=6))
    assert browser().put("/api/session/phone", json={"code": late}).status_code == 409


def test_a_disconnected_phone_loses_the_screen_at_once(owner, church, phone, monkeypatch):
    monkeypatch.setattr("app.routers.screen.CHECK_AGAIN_SECONDS", 0.1)
    mine = phone()
    with mine.websocket_connect(
        f"wss://192.168.1.5:8443{church}/screen/live?view=operator"
    ) as socket:
        assert socket.receive_json()["slide"] is None
        listed = owner.get(f"{church}/phones").json()
        assert [one["name"] for one in listed] == ["Amani"]
        assert owner.delete(f"{church}/phones/{listed[0]['id']}").status_code == 204
        with pytest.raises(WebSocketDisconnect):
            while True:
                socket.receive_json()
    assert mine.get("/api/churches").status_code == 401


def test_phones_need_the_open_door(owner, church):
    answer = owner.put(f"{church}/phones", json={"name": "Amani", "role": "remote"})
    assert answer.status_code == 409


# The door


def test_other_websites_cannot_use_somebody_who_is_signed_in(owner, person, church):
    theirs = person("operator")
    service = {"name": "Ibada", "starts_at": "2026-12-28T09:00:00+03:00"}
    evil = {"origin": "https://evil.example"}
    assert theirs.post(f"{church}/services", json=service, headers=evil).status_code == 403
    with pytest.raises(WebSocketDisconnect):
        with theirs.websocket_connect(
            f"wss://192.168.1.5:8443{church}/screen/live?view=operator", headers=evil
        ):
            pass
    assert theirs.get("/api/churches", headers={"host": "evil.example"}).status_code == 403
    assert theirs.post(f"{church}/services", json=service).status_code == 201


def test_a_browser_cannot_pretend_to_be_on_this_computer(owner, browser):
    for header in ("sautinexa.away", "x-forwarded-for", "forwarded", "x-real-ip"):
        answer = browser().get("/api/session", headers={header: "127.0.0.1"})
        assert answer.json()["away"] is True


def test_the_door_serves_only_the_dashboard(owner, browser, settings):
    (settings.dashboard_dir.parent / "secret.txt").write_text("secret")
    away = browser()
    for page in ("/", "/remote"):
        answer = away.get(page)
        assert "The dashboard" in answer.text
        assert "frame-ancestors 'none'" in answer.headers["content-security-policy"]
        assert "strict-transport-security" not in answer.headers  # it would block the warning page
    for page in ("/docs", "/openapi.json", "/..%2fsecret.txt", "/%2e%2e/secret.txt", "/projector"):
        assert away.get(page).status_code == 404


def test_the_projector_and_obs_need_no_sign_in_here(owner, church, browser):
    here = browser(away=False)
    with here.websocket_connect(
        f"ws://localhost{church}/screen/live?view=obs", headers=DASHBOARD
    ) as socket:
        assert socket.receive_json()["obs"] == 1
    with pytest.raises(WebSocketDisconnect):
        with browser().websocket_connect(f"wss://192.168.1.5:8443{church}/screen/live?view=obs"):
            pass


@contextmanager
def really_open(client):
    try:
        assert client.put("/api/network", json={"on": True}).json()["on"]
        yield f"https://127.0.0.1:{client.app.state.door.port}"
    finally:
        client.app.state.door.close()


def get(address, trust):
    return urllib.request.urlopen(address, context=trust, timeout=5)


def test_the_real_door_is_encrypted_and_closes(owner, browser, settings):
    browser()  # writes the page
    with really_open(owner) as address:
        # Not trusted by itself, but it is exactly the certificate that this computer made.
        with pytest.raises(urllib.error.URLError, match="CERTIFICATE_VERIFY_FAILED"):
            get(address, ssl.create_default_context())
        file = owner.app.state.door._certificate
        trust = ssl.create_default_context(cafile=file)
        trust.check_hostname = False
        for _ in range(50):
            try:
                assert b"The dashboard" in get(f"{address}/remote", trust).read()
                break
            except ConnectionError:
                time.sleep(0.1)
        assert json.load(get(f"{address}/api/session", trust))["away"] is True
        with pytest.raises(urllib.error.HTTPError) as refused:
            get(f"{address}/api/churches", trust)
        assert refused.value.code == 401
        if os.name == "posix":  # Windows protects a file by its folder, not by these numbers
            assert file.stat().st_mode & 0o077 == 0
        assert owner.put("/api/network", json={"on": False}).json()["on"] is False
        with pytest.raises(urllib.error.URLError):
            get(address, trust)


def test_the_door_opens_again_after_a_restart_only_if_it_was_open(owner, browser, settings):
    browser()
    with really_open(owner):
        pass
    for wanted in (True, False):
        app = create_app(settings, FakeSpeech())
        with TestClient(app, base_url="http://localhost") as again:
            assert app.state.door.is_open is wanted
            sign_in(again, "lyn", PASSWORD)
            again.put("/api/network", json={"on": False})


def test_a_port_that_is_taken_is_explained(owner, browser):
    browser()
    with really_open(owner) as address:
        other = door.Door(
            None,
            owner.app.state.door._dashboard,
            owner.app.state.door._certificate,
            int(address.rpartition(":")[2]),
        )
        other.open()
        assert not other.is_open and "Another program" in other.problem


def test_the_certificate_is_kept_and_repaired(tmp_path):
    file = tmp_path / "wifi.pem"
    first = certificate(file).read_bytes()
    assert certificate(file).read_bytes() == first
    file.write_text("damaged")
    assert b"PRIVATE KEY" in certificate(file).read_bytes()


# Backups


def test_accounts_stay_out_of_backups_and_survive_a_restore(owner, settings, church, tmp_path):
    made = owner.put("/api/backups").json()
    copy = tmp_path / "copy"
    with zipfile.ZipFile(settings.backups_dir / made["name"]) as archive:
        archive.extract("sautinexa.db", copy)
    assert b"scrypt$" not in (copy / "sautinexa.db").read_bytes()
    with closing(sqlite3.connect(copy / "sautinexa.db")) as database:
        for table in LOCAL_TABLES:
            assert database.execute(f"SELECT count(*) FROM {table}").fetchone() == (0,)

    data = {"name": "New", "username": "new-person", "password": OTHER, "role": "operator"}
    owner.put(f"{church}/people", json=data)
    assert owner.put(f"/api/backups/{made['name']}/restore").status_code == 200
    assert owner.get("/api/session").json()["owner"] is True
    assert len(owner.get(f"{church}/people").json()) == 2
    with Session(owner.app.state.engine) as session:
        newest = session.scalars(select(AccessEvent.what).order_by(AccessEvent.id.desc())).first()
    assert newest.startswith("Restored the backup")
