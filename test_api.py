from fastapi.testclient import TestClient
from api.index import app

c = TestClient(app)

def test_label_lifecycle():
    r = c.post("/api/login", json={"username": "admin", "password": "admin-password"})
    h = {"Authorization": "Bearer " + r.json()["token"]}
    i = c.post("/api/labels", headers=h, json={"name": "t", "design": {}}).json()["id"]
    c.delete(f"/api/labels/{i}", headers=h)
    assert i in [x["id"] for x in c.get("/api/labels?trash=true", headers=h).json()]
    c.post(f"/api/labels/{i}/restore", headers=h)
    assert i in [x["id"] for x in c.get("/api/labels", headers=h).json()]
    assert c.get("/api/health").status_code == 200
