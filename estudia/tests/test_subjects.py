def test_create_and_list(client):
    r = client.post("/subjects", json={"name": "  Biology  "})
    assert r.status_code == 201
    assert r.json()["name"] == "Biology"
    assert [s["name"] for s in client.get("/subjects").json()] == ["Biology"]


def test_empty_name_rejected(client):
    assert client.post("/subjects", json={"name": "   "}).status_code == 422


def test_duplicate_name_case_insensitive(client):
    client.post("/subjects", json={"name": "Biology"})
    assert client.post("/subjects", json={"name": "biology"}).status_code == 409


def test_rename(client, subject):
    r = client.patch(f"/subjects/{subject['id']}", json={"name": "Anatomy II"})
    assert r.status_code == 200 and r.json()["name"] == "Anatomy II"


def test_rename_to_own_name_is_ok(client, subject):
    r = client.patch(f"/subjects/{subject['id']}", json={"name": "Anatomy"})
    assert r.status_code == 200


def test_not_found(client):
    assert client.patch("/subjects/99", json={"name": "x"}).status_code == 404
    assert client.delete("/subjects/99").status_code == 404


def test_delete_subject_removes_subject_and_all_data(client):
    created = client.post("/subjects", json={"name": "Historia"})
    assert created.status_code == 201
    subject_id = created.json()["id"]

    assert client.delete(f"/subjects/{subject_id}").status_code == 204
    assert client.get(f"/subjects/{subject_id}").status_code == 404
    assert all(item["id"] != subject_id for item in client.get("/subjects").json())


def test_create_and_list_with_confirmation(client):
    assert client.post("/subjects", json={"name": "Biology"}).status_code == 201
    r = client.post(
        "/subjects",
        json={"name": "  Chemistry  ", "confirmation": "I confirm this subject."},
    )
    assert r.status_code == 201
    assert r.json()["name"] == "Chemistry"
    assert r.json()["confirmation"] == "I confirm this subject."
    assert [s["name"] for s in client.get("/subjects").json()] == ["Biology", "Chemistry"]


def test_subject_menu_and_delete_dialog(client, subject):
    # Test if the subject menu can be accessed and the delete dialog is functional
    r = client.get(f"/subjects/{subject['id']}/menu")
    assert r.status_code == 200
    assert "Delete Subject" in r.text

    # Simulate opening the delete dialog
    r = client.get(f"/subjects/{subject['id']}/delete-dialog")
    assert r.status_code == 200
    assert "Are you sure you want to delete" in r.text
