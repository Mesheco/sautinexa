import io
import uuid
from datetime import timedelta

import pytest
from docx import Document
from sqlalchemy.orm import Session

from app.models import AudioSession, TranscriptSegment, utc_now
from app.sermons.highlights import choose_highlights
from app.sermons.search import excerpt
from app.sermons.topics import suggest_topics
from tests.test_scripture import approve, saved

SERMON = [
    "Good morning church, please find your seats.",
    "Today I want to speak about the grace of God in an ordinary week.",
    "Grace is not a reward for the people who worked the hardest.",
    "My neighbour bought a new motorbike on Tuesday and he is very proud of it.",
    "When grace enters a home, forgiveness becomes possible again.",
    "The Lord is my shepherd I shall not want he maketh me to lie down in green pastures.",
    "Some of you have carried a debt of forgiveness for many years.",
    "God's grace gives us strength to forgive the people who hurt us.",
    "Can anybody here say amen to that this morning, my friends?",
    "The offering baskets are near the door on your left side.",
    "So take grace home with you, and forgive somebody before Sunday.",
]


def speak(client, service, *lines, language="en", minutes_ago=0):
    """Puts lines in the transcript, as if they had been spoken."""
    with Session(client.app.state.engine) as session:
        audio = AudioSession(
            service_id=uuid.UUID(service.split("/")[-1]),
            language="auto",
            model="fake",
            started_at=utc_now() - timedelta(minutes=minutes_ago),
        )
        session.add(audio)
        session.flush()
        for number, text in enumerate(lines):
            session.add(
                TranscriptSegment(
                    audio_session_id=audio.id,
                    start_ms=number * 5000,
                    end_ms=number * 5000 + 4000,
                    text=text,
                    language=language,
                )
            )
        session.commit()


def add_passage(client, service, passage):
    card = client.post(f"{service}/scripture", json={"passage": passage}).json()
    assert approve(client, service, card).status_code == 200
    return card


def another_service(client, service, name, day="2026-12-20"):
    church = service.split("/services/")[0]
    created = client.post(
        f"{church}/services", json={"name": name, "starts_at": f"{day}T09:00:00+03:00"}
    ).json()
    return f"{church}/services/{created['id']}"


def found(client, service, words):
    church = service.split("/services/")[0]
    return client.get(f"{church}/sermons", params={"words": words}).json()


# The record


def test_a_record_starts_empty_and_keeps_what_is_written(client, service):
    empty = client.get(f"{service}/record").json()
    assert (empty["title"], empty["topics"], empty["key_points"], empty["lines"]) == ("", [], [], 0)

    written = {
        "title": " Neema ya Mungu ",
        "preacher": "Ngũgĩ",
        "summary": "One.\n\nTwo.",
        "topics": ["Grace"],
        "key_points": ["Forgive early."],
    }
    client.put(f"{service}/record", json=written)
    client.put(f"{service}/record", json={**written, "preacher": "Pastor Ngũgĩ"})

    record = client.get(f"{service}/record").json()
    assert (record["title"], record["preacher"]) == ("Neema ya Mungu", "Pastor Ngũgĩ")
    assert record["summary"] == "One.\n\nTwo."
    assert record["key_points"] == [{"text": "Forgive early.", "word_for_word": False}]


@pytest.mark.parametrize(
    "wrong", [{"title": "x" * 161}, {"topics": [" "]}, {"key_points": ["x"] * 21}]
)
def test_a_record_that_is_too_long_or_blank_is_refused(client, service, wrong):
    assert client.put(f"{service}/record", json=wrong).status_code == 422


def test_another_church_cannot_open_the_record(client, service):
    other = client.post("/api/churches", json={"name": "Other"}).json()
    elsewhere = f"/api/churches/{other['id']}/services/{service.split('/')[-1]}"
    for address in ("record", "record/suggestions", "record/file.pdf"):
        assert client.get(f"{elsewhere}/{address}").status_code == 404
    assert client.put(f"{elsewhere}/record", json={}).status_code == 404


def test_only_exact_words_are_called_word_for_word(client, service):
    speak(client, service, *SERMON)
    points = [SERMON[2], SERMON[2].replace("not", "always")]
    record = client.put(f"{service}/record", json={"key_points": points}).json()
    assert [point["word_for_word"] for point in record["key_points"]] == [True, False]


# Suggestions


def test_key_points_are_sentences_from_the_transcript(client, service):
    speak(client, service, *SERMON)
    ideas = client.get(f"{service}/record/suggestions").json()

    assert 1 <= len(ideas["key_points"]) <= 5
    assert all(point in SERMON for point in ideas["key_points"])
    assert ideas["key_points"] == sorted(ideas["key_points"], key=SERMON.index)
    assert all("grace" in p.lower() or "forgive" in p.lower() for p in ideas["key_points"])
    assert ideas["topics"][:2] == ["Grace", "Forgiveness"]
    # Asking for ideas saves nothing.
    assert client.get(f"{service}/record").json()["key_points"] == []


def test_quoted_scripture_is_not_a_key_point(client, service):
    speak(client, service, *SERMON)
    ideas = client.get(f"{service}/record/suggestions").json()
    assert ideas["key_points"]
    assert not any("shepherd" in point for point in ideas["key_points"])


def test_a_short_transcript_gives_no_suggestions(client, service):
    nothing = {"topics": [], "key_points": []}
    assert client.get(f"{service}/record/suggestions").json() == {"lines": 0, **nothing}
    speak(client, service, "Welcome everybody to the house of the Lord today.")
    assert client.get(f"{service}/record/suggestions").json() == {"lines": 1, **nothing}
    speak(client, service, SERMON[2])
    assert len(client.get(f"{service}/record/suggestions").json()["key_points"]) == 1


def test_kiswahili_sermons_get_kiswahili_topics():
    lines = [
        ("neema ya mungu inatutosha kila siku katika maisha yetu", "sw"),
        ("tunaomba kwa sababu ya neema yake", "sw"),
        ("msichoke kuomba maana neema iko nasi", "sw"),
        ("basi tuombe pamoja", "sw"),
    ]
    assert set(suggest_topics(lines)) == {"Neema", "Maombi"}


@pytest.mark.parametrize(
    "ordinary",
    ["the nyumba is big", "tunapendekeza chakula", "a sincere single person", "he crossed over"],
)
def test_similar_words_are_not_topics(ordinary):
    assert suggest_topics([(ordinary, "en")] * 5) == []


def test_repeated_sentences_do_not_fill_the_key_points():
    same = ("God's grace gives us strength to forgive the people who hurt us.", "en")
    other = [(line, "en") for line in SERMON]
    chosen = choose_highlights([same, same, same, *other], lambda *_: False)
    assert len(chosen) == len(set(chosen))


# Search


def test_every_sermon_is_listed_newest_first(client, service):
    earlier = another_service(client, service, "Midweek prayer")
    speak(client, earlier, "Welcome.")
    listed = found(client, service, "")
    assert [(one["service"]["name"], one["lines"]) for one in listed] == [
        ("Ibada", 0),
        ("Midweek prayer", 1),
    ]


def test_search_looks_in_the_transcript_and_the_record(client, service):
    speak(client, service, *SERMON)
    earlier = another_service(client, service, "Midweek")
    client.put(
        f"{earlier}/record",
        json={"title": "Living by grace", "preacher": "Ngũgĩ wa Njoroge", "topics": ["Grace"]},
    )

    spoken, written = found(client, service, "grace")
    assert spoken["matches"][0] == {
        "where": "Transcript",
        "text": SERMON[1],
        "spoken_at": spoken["matches"][0]["spoken_at"],
    }
    assert (len(spoken["matches"]), spoken["more"]) == (3, 2)
    assert [match["where"] for match in written["matches"]] == ["Title", "Topic"]
    assert [one["title"] for one in found(client, service, "NGUGI")] == ["Living by grace"]
    assert found(client, service, "race") == []  # only the beginnings of words
    assert found(client, service, "grace motorbike") == []  # every word, in one place
    assert found(client, service, "50% _") == []


def test_a_passage_is_found_in_either_language(client, service):
    add_passage(client, service, "Romans 8:28-30")
    waiting = another_service(client, service, "Not approved")
    client.post(f"{waiting}/scripture", json={"passage": "Romans 8:28"})

    for words in ("Romans 8:29", "Warumi 8", "romans", "Warumi 8:30-31"):
        [one] = found(client, service, words)
        assert one["service"]["name"] == "Ibada"
        assert one["matches"][0]["text"] == "Romans 8:28-30"
    assert found(client, service, "Romans 8:31") == []


def test_search_stays_inside_the_church(client, service):
    speak(client, service, *SERMON)
    other = client.post("/api/churches", json={"name": "Other"}).json()
    assert client.get(f"/api/churches/{other['id']}/sermons?words=grace").json() == []


def test_search_needs_a_word(client, service):
    church = service.split("/services/")[0]
    assert client.get(f"{church}/sermons", params={"words": "?!"}).status_code == 422


def test_a_long_text_is_cut_around_the_match():
    text = f"{'before ' * 40}grace {'after ' * 40}"
    cut = excerpt(text, text.index("grace"))
    assert "grace" in cut and cut.startswith("…before") and cut.endswith("after…")
    assert len(cut) < 200


# Passages


def test_projected_verses_are_part_of_the_record(client, service):
    card = add_passage(client, service, "John 3:16")
    add_passage(client, service, "Psalm 23:1")
    add_passage(client, service, "John 3:16")
    client.put(f"{service}/scripture/{card['id']}/projection")
    screen = f"{service.split('/services/')[0]}/screen"
    stage = client.app.state.stages.of(uuid.UUID(service.split("/")[3]))
    for _ in range(2):
        response = client.patch(screen, json={"action": "next", "version": stage._version})
        assert response.status_code == 204

    passages = client.get(f"{service}/record").json()["passages"]
    assert [(one["label"], one["projected"]) for one in passages] == [
        ("John 3:16", True),
        ("Psalm 23:1", False),
        ("John 3:17-18", True),
    ]
    assert [verse["number"] for verse in passages[2]["verses"]] == [17, 18]


# Files


def fill(client, service):
    speak(client, service, *SERMON)
    speak(client, service, "karibuni sana", language="sw")
    add_passage(client, service, "Warumi 8:28")
    client.put(
        f"{service}/record",
        json={
            "title": 'Grace: "at home" / nyumbani',
            "preacher": "Ngũgĩ & <b>Sons</b>",
            "summary": "First.\n\nSecond \x07< third.",
            "topics": ["Grace"],
            "key_points": [SERMON[2], "Forgive early."],
        },
    )


def word_texts(client, service, options=""):
    response = client.get(f"{service}/record/file.docx{options}")
    assert response.status_code == 200
    return [p.text for p in Document(io.BytesIO(response.content)).paragraphs], response


def test_the_word_file_has_the_whole_record(client, service):
    fill(client, service)
    texts, response = word_texts(client, service)

    assert texts[:3] == ['Grace: "at home" / nyumbani', "Ngũgĩ & <b>Sons</b>", "Neema Chapel"]
    assert "27 December 2026" in texts[3]
    assert "Second < third." in texts
    # The preacher's words and the church's words can be told apart.
    assert f"“{SERMON[2]}”" in texts
    assert "Forgive early." in texts
    [verse] = [text for text in texts if text.startswith("28 ")]
    [passage] = saved(client, service)
    assert verse == f"28 {passage['verses'][0]['text']}"
    assert any("Biblica, Inc." in text for text in texts)  # its licence asks for this
    assert any("speech recognition, and not checked" in text for text in texts)
    assert any(text.endswith("\tkaribuni sana") for text in texts)
    name = response.headers["content-disposition"]
    assert name == ("attachment; filename*=UTF-8''2026-12-27%20Grace%20at%20home%20nyumbani.docx")


def test_the_transcript_can_be_left_out(client, service):
    fill(client, service)
    texts, _ = word_texts(client, service, "?transcript=false")
    assert "Transcript" not in texts
    assert "Scripture" in texts


def test_the_pdf_opens_and_an_empty_record_is_fine(client, service):
    empty = client.get(f"{service}/record/file.pdf")
    fill(client, service)
    full = client.get(f"{service}/record/file.pdf")
    for response in (empty, full):
        assert response.status_code == 200
        assert response.content.startswith(b"%PDF-")
        assert response.content.rstrip().endswith(b"%%EOF")
    assert len(full.content) > len(empty.content)
