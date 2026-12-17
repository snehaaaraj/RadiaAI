import pytest
from fastapi.testclient import TestClient


@pytest.mark.unit
def test_snapshot_requires_radia_user_and_serves_only_listed_assets(secured_app, entra_tokens):
    client = TestClient(secured_app)
    url = "/api/v1/windrunner/snapshot/"

    assert client.get(url + "data.json").status_code == 401
    assert client.get(url + "data.json", headers=entra_tokens.headers(roles=[])).status_code == 403

    headers = entra_tokens.headers()
    data = client.get(url + "data.json", headers=headers)
    assert data.status_code == 200
    assert data.headers["cache-control"] == "private, no-store"
    assert data.headers["content-encoding"] == "gzip"
    assert data.json()["functions"]
    assert client.get(url + "index.html", headers=headers).status_code == 200
    assert client.get(url + "img/idef311.png", headers=headers).status_code == 200
    assert client.get(url + "data.json.gz", headers=headers).status_code == 404
    assert client.get(url + "img%2F..%2Fdata.json.gz", headers=headers).status_code == 404
