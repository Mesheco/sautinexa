import uuid

import pytest

SUNDAY = "2026-12-27T09:00:00+03:00"


def add_church(client, name="Neema Chapel"):
    response = client.post("/api/churches", json={"name": name, "location": "Nakuru"})
    assert response.status_code == 201
    return response.json()


def test_a_new_church_is_listed(client):
    assert client.get("/api/churches").json() == []

    church = add_church(client, "  Neema Chapel  ")

    assert church["name"] == "Neema Chapel"
    assert client.get("/api/churches").json() == [church]


def test_duplicate_church_names_are_refused(client):
    add_church(client)

    response = client.post("/api/churches", json={"name": "Neema Chapel"})

    assert response.status_code == 409
    assert len(client.get("/api/churches").json()) == 1


@pytest.mark.parametrize("name", ["", "   ", "x" * 121])
def test_invalid_church_names_are_refused(client, name):
    assert client.post("/api/churches", json={"name": name}).status_code == 422


def test_service_times_are_stored_in_utc(client):
    church = add_church(client)

    client.post(
        f"/api/churches/{church['id']}/services", json={"name": "Ibada", "starts_at": SUNDAY}
    )

    services = client.get(f"/api/churches/{church['id']}/services").json()
    assert [(s["name"], s["starts_at"]) for s in services] == [("Ibada", "2026-12-27T06:00:00Z")]


def test_a_service_time_needs_a_time_zone(client):
    church = add_church(client)
    response = client.post(
        f"/api/churches/{church['id']}/services",
        json={"name": "Ibada", "starts_at": "2026-12-27T09:00:00"},
    )
    assert response.status_code == 422


def test_duplicate_services_are_refused(client):
    url = f"/api/churches/{add_church(client)['id']}/services"
    body = {"name": "Ibada", "starts_at": SUNDAY}

    assert client.post(url, json=body).status_code == 201
    assert client.post(url, json=body).status_code == 409


def test_each_church_lists_only_its_own_services(client):
    first, second = add_church(client, "First"), add_church(client, "Second")
    client.post(
        f"/api/churches/{first['id']}/services", json={"name": "Ibada", "starts_at": SUNDAY}
    )

    assert len(client.get(f"/api/churches/{first['id']}/services").json()) == 1
    assert client.get(f"/api/churches/{second['id']}/services").json() == []


def test_an_unknown_church_is_not_found(client):
    url = f"/api/churches/{uuid.uuid4()}/services"
    assert client.get(url).status_code == 404
    assert client.post(url, json={"name": "Ibada", "starts_at": SUNDAY}).status_code == 404
