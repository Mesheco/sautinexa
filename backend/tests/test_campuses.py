"""Church details, campuses, and changing a service."""

from tests.test_access import second_church


def paths(service):
    return service.split("/services/")[0]


def test_church_details_can_be_changed(client, service):
    church = paths(service)
    changed = client.patch(church, json={"name": "Neema Centre", "location": "Nakuru"})
    assert changed.json()["name"] == "Neema Centre"
    second_church(client)
    assert client.patch(church, json={"name": "Upendo"}).status_code == 409


def test_campuses_belong_to_one_church(client, service):
    church = paths(service)
    made = client.post(f"{church}/campuses", json={"name": "Westlands"}).json()
    assert client.post(f"{church}/campuses", json={"name": "westlands"}).status_code == 409
    other = second_church(client)
    assert client.get(f"{other}/campuses").json() == []
    assert client.delete(f"{other}/campuses/{made['id']}").status_code == 404
    wrong = {"name": "x", "starts_at": "2026-12-27T09:00:00+03:00", "campus_id": made["id"]}
    assert client.post(f"{other}/services", json=wrong).status_code == 404
    renamed = client.patch(f"{church}/campuses/{made['id']}", json={"name": "WESTLANDS"})
    assert renamed.json()["name"] == "WESTLANDS"


def test_a_service_has_a_campus_and_outlives_it(client, service):
    church = paths(service)
    campus = client.post(f"{church}/campuses", json={"name": "Westlands"}).json()["id"]
    data = {"name": "Second", "starts_at": "2026-12-27T11:00:00+03:00", "campus_id": campus}
    assert client.patch(service, json=data).json()["campus_id"] == campus
    assert client.delete(f"{church}/campuses/{campus}").status_code == 204
    kept = client.get(f"{church}/services").json()[0]
    assert (kept["name"], kept["campus_id"]) == ("Second", None)
