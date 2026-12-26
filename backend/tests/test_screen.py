"""The projector: only approved passages, and only when the operator says so."""

import sqlite3

import pytest
from starlette.websockets import WebSocketDisconnect

from tests.fakes import DASHBOARD, SILENCE, SPEECH, listen, read_until_closed

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 50


@pytest.fixture
def screen(service):
    return service.split("/services/")[0] + "/screen"


def watch(client, screen, view="operator", headers=DASHBOARD):
    return client.websocket_connect(f"ws://localhost{screen}/live?view={view}", headers=headers)


def now(client, screen):
    """What a page that opens at this moment would show."""
    with watch(client, screen) as socket:
        return socket.receive_json()


def add(client, service, passage, status="approved"):
    found = client.post(f"{service}/scripture", json={"passage": passage}).json()
    if status != "pending":
        seen = f"{found['label']} {found['translation']}"
        answer = client.patch(
            f"{service}/scripture/{found['id']}", json={"status": status, "seen": seen}
        )
        assert answer.status_code == 200
    return found


def project(client, service, passage):
    found = add(client, service, passage)
    path = f"{service}/scripture/{found['id']}/projection"
    assert client.put(path).status_code == 204
    return found


def press(client, screen, action):
    version = now(client, screen)["version"]
    return client.patch(screen, json={"action": action, "version": version})


def words(state):
    return " ".join(piece["text"] for piece in state["slide"]["pieces"])


def test_the_screen_starts_empty(client, screen):
    state = now(client, screen)
    assert state["slide"] is None
    assert state["style"]["theme"] == "night"


def test_an_approved_passage_reaches_every_open_page(client, service, screen):
    found = add(client, service, "John 3:16")
    with watch(client, screen, "projector") as projector, watch(client, screen, "obs") as obs:
        projector.receive_json(), projector.receive_json(), obs.receive_json()
        client.put(f"{service}/scripture/{found['id']}/projection")
        state = projector.receive_json()
        assert state == obs.receive_json()
    assert state["slide"]["label"] == "John 3:16"
    assert state["slide"]["translation_name"] == "King James Version"
    assert words(state) == found["verses"][0]["text"]
    assert (state["projectors"], state["obs"]) == (1, 1)


@pytest.mark.parametrize("status", ["pending", "rejected"])
def test_a_passage_that_is_not_approved_is_refused(client, service, screen, status):
    found = add(client, service, "John 3:16", status)
    answer = client.put(f"{service}/scripture/{found['id']}/projection")
    assert answer.status_code == 409
    assert now(client, screen)["slide"] is None


def test_listening_never_changes_the_screen(client, service, screen, speech):
    project(client, service, "John 3:16")
    before = now(client, screen)
    speech.texts = iter(["Romans chapter 8 verse 28", "Psalm 23 verse 1"])
    with listen(client, service) as socket:
        socket.receive_json()
        for sound in (SPEECH, SILENCE, SPEECH, SILENCE):
            socket.send_bytes(sound)
        socket.send_text("stop")
        heard = [m for m in read_until_closed(socket) if m["type"] == "scripture"]
    assert len(heard) == 2
    assert now(client, screen) == before


def test_changing_the_bible_leaves_the_slide_alone(client, service, screen):
    project(client, service, "John 3:16")
    before = now(client, screen)
    church = screen.removesuffix("/screen")
    assert client.patch(f"{church}/bibles", json={"english_bible": "WEB"}).status_code == 200
    assert now(client, screen) == before


def test_a_passage_on_the_screen_cannot_be_undone(client, service, screen):
    found = project(client, service, "John 3:16")
    path = f"{service}/scripture/{found['id']}"
    answer = client.patch(path, json={"status": "pending"})
    assert answer.status_code == 409
    assert "on the projector" in answer.json()["detail"]
    press(client, screen, "clear")
    assert client.patch(path, json={"status": "pending"}).status_code == 200


def test_next_and_previous_move_through_the_passage_and_past_it(client, service, screen):
    project(client, service, "John 3:16-18")
    first = now(client, screen)["slide"]
    assert first["pages"] > 1 and first["previous"] == "John 3:15"
    for _ in range(first["pages"] - 1):
        assert press(client, screen, "next").status_code == 204
    assert now(client, screen)["slide"]["next"] == "John 3:19"
    press(client, screen, "next")
    beyond = now(client, screen)["slide"]
    assert beyond["label"] == "John 3:19" and beyond["detection_id"] is None
    press(client, screen, "previous")
    assert now(client, screen)["slide"]["label"] == "John 3:18"


def test_there_is_nothing_after_the_last_verse(client, service, screen):
    project(client, service, "John 3:36")  # the test Bible has only this chapter of John
    while now(client, screen)["slide"]["next"]:
        press(client, screen, "next")
    before = now(client, screen)
    assert press(client, screen, "next").status_code == 409
    assert now(client, screen) == before


def test_a_press_that_was_meant_for_another_slide_is_refused(client, service, screen):
    project(client, service, "John 3:16")
    old = now(client, screen)["version"]
    project(client, service, "Romans 8:28")
    answer = client.patch(screen, json={"action": "next", "version": old})
    assert answer.status_code == 409
    assert now(client, screen)["slide"]["label"] == "Romans 8:28"


def test_hide_keeps_the_slide_and_clear_removes_it(client, service, screen):
    project(client, service, "John 3:16")
    press(client, screen, "hide")
    state = now(client, screen)
    assert state["hidden"] and state["slide"]["label"] == "John 3:16"
    press(client, screen, "show")
    assert not now(client, screen)["hidden"]
    press(client, screen, "clear")
    assert now(client, screen)["slide"] is None
    assert press(client, screen, "hide").status_code == 409


def test_what_was_shown_is_recorded(client, service, screen, migrated_url):
    found = project(client, service, "John 3:16")
    press(client, screen, "hide")
    press(client, screen, "show")
    project(client, service, "Romans 8:28-30")
    rows = sqlite3.connect(migrated_url.removeprefix("sqlite:///")).execute(
        "SELECT detection_id, book, chapter, first_verse, last_verse, ended_at IS NULL"
        " FROM projected_slides ORDER BY shown_at"
    )
    rows = rows.fetchall()
    assert rows[0] == (found["id"].replace("-", ""), 43, 3, 16, None, 0)
    assert rows[1][1:] == (43, 3, 16, None, 0)  # shown again after it was hidden
    assert rows[2][1:] == (45, 8, 28, 30, 1)
    assert len(rows) == 3


def test_text_size_keeps_the_same_words_on_the_screen(client, service, screen):
    project(client, service, "Romans 8:28-39")
    press(client, screen, "next")
    press(client, screen, "next")
    verse = now(client, screen)["slide"]["pieces"][0]["verse"]
    assert client.patch(f"{screen}/style", json={"text_size": "extra"}).status_code == 204
    state = now(client, screen)
    assert state["style"]["text_size"] == "extra"
    assert verse in [piece["verse"] for piece in state["slide"]["pieces"]]


def together(client, screen, on=True):
    answer = client.patch(f"{screen}/style", json={"both_languages": on})
    assert answer.status_code == 204


def test_one_language_is_the_usual(client, service, screen):
    project(client, service, "John 3:16")
    state = now(client, screen)
    assert state["style"]["both_languages"] is False and state["slide"]["second"] is None


@pytest.mark.parametrize(
    "said, other", [("Zaburi 23:1", "Psalm 23:1"), ("Psalm 23:1", "Zaburi 23:1")]
)
def test_both_languages_come_from_the_bibles(client, service, screen, said, other):
    together(client, screen)
    shown = project(client, service, said)
    slide = now(client, screen)["slide"]
    assert (slide["label"], slide["translation"]) == (shown["label"], shown["translation"])
    # The words are exactly those that the other Bible has.
    found = add(client, service, other, "pending")
    second = slide["second"]
    assert (second["label"], second["translation"]) == (found["label"], found["translation"])
    assert {slide["language"], second["language"]} == {"en", "sw"}
    assert [piece["text"] for piece in second["pieces"]] == [found["verses"][0]["text"]]


def test_both_languages_move_together(client, service, screen):
    together(client, screen)
    project(client, service, "John 3:16-18")
    seen = {}
    for _ in range(12):
        slide = now(client, screen)["slide"]
        numbers = [piece["verse"] for piece in slide["pieces"]]
        assert numbers == [piece["verse"] for piece in slide["second"]["pieces"]]
        seen.update(dict.fromkeys(numbers))
        if 20 in seen:
            break
        press(client, screen, "next")
    assert list(seen) == [16, 17, 18, 19, 20]  # also after the end of the passage


def test_the_second_language_can_come_and_go(client, service, screen, migrated_url):
    project(client, service, "Romans 8:28")
    alone = now(client, screen)["slide"]
    together(client, screen)
    assert now(client, screen)["slide"]["second"]["label"] == "Warumi 8:28"
    together(client, screen, on=False)
    assert now(client, screen)["slide"] == alone
    rows = sqlite3.connect(migrated_url.removeprefix("sqlite:///")).execute(
        "SELECT count(*) FROM projected_slides"
    )
    assert rows.fetchone() == (1,)  # the congregation saw one passage, not three


def test_pictures(client, screen):
    style = f"{screen}/style"
    assert client.patch(style, json={"theme": "picture"}).status_code == 409
    assert client.put(f"{screen}/images/background", content=PNG).status_code == 204
    assert client.patch(style, json={"theme": "picture"}).status_code == 204
    assert now(client, screen)["style"]["background"]
    image = client.get(f"{screen}/images/background")
    assert image.content == PNG and image.headers["content-type"] == "image/png"
    # Without its picture, the theme goes back to the usual one.
    assert client.delete(f"{screen}/images/background").status_code == 204
    state = now(client, screen)
    assert state["style"]["theme"] == "night" and state["style"]["background"] is None
    assert client.get(f"{screen}/images/background").status_code == 404


def test_only_small_pictures_are_accepted(client, screen):
    path = f"{screen}/images/logo"
    assert client.put(path, content=b"<svg onload='alert(1)'/>").status_code == 422
    assert client.put(path, content=PNG + bytes(10_000_000)).status_code == 413
    assert now(client, screen)["style"]["logo"] is None


def test_one_church_never_sees_another(client, service, screen):
    other = client.post("/api/churches", json={"name": "Other"}).json()["id"]
    found = project(client, service, "John 3:16")
    assert now(client, f"/api/churches/{other}/screen")["slide"] is None
    path = service.replace(service.split("/")[3], other)
    assert client.put(f"{path}/scripture/{found['id']}/projection").status_code == 404


def test_another_website_cannot_watch(client, screen):
    with pytest.raises(WebSocketDisconnect), watch(client, screen, headers={"origin": "http://x"}):
        pass


def test_a_closed_window_is_noticed(client, screen):
    with watch(client, screen) as operator:
        assert operator.receive_json()["projectors"] == 0
        with watch(client, screen, "projector"):
            assert operator.receive_json()["projectors"] == 1
        assert operator.receive_json()["projectors"] == 0


def test_search(client, service, screen):
    church = screen.removesuffix("/screen")
    found = client.get(f"{church}/search", params={"words": "only begotten"}).json()
    assert [one["label"] for one in found] == ["John 3:16", "John 3:18"]
    swahili = client.get(f"{church}/search", params={"words": "mchungaji"}).json()
    assert swahili[0]["label"] == "Zaburi 23:1"
    assert client.get(f"{church}/search", params={"words": "a"}).json() == []
    assert client.get(f"{church}/search", params={"words": "100%_"}).json() == []
    typed = {"passage": "Zaburi 23:1", "language": "sw"}
    added = client.post(f"{service}/scripture", json=typed).json()
    assert added["translation"] == "NENO"
