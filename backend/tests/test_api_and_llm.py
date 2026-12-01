"""HTTP API behaviour and the LLM fact checker (no network calls)."""
import os

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    os.environ["WORLDGEN_DB"] = str(tmp_path_factory.mktemp("db") / "test.sqlite3")
    os.environ["WORLDGEN_LLM"] = "off"
    import importlib

    import app.main as main
    importlib.reload(main)
    return TestClient(main.app)


def test_world_lifecycle(client):
    meta = client.get("/api/meta").json()
    assert meta["llm"]["available"] is False
    r = client.post("/api/worlds", json={"config": {"seed": 9, "size": "small", "history_depth": 0.4}})
    assert r.status_code == 200
    wid = r.json()["id"]
    payload = client.get(f"/api/worlds/{wid}").json()
    assert payload["entities"]["countries"] and len(payload["map"]["polygons"]) == len(payload["map"]["water"])

    r = client.patch(f"/api/worlds/{wid}/entities/country/0", json={"name": "Testland", "notes": "hello"})
    assert r.status_code == 200
    payload = client.get(f"/api/worlds/{wid}").json()
    assert payload["entities"]["countries"][0]["name"] == "Testland"

    r = client.post(f"/api/worlds/{wid}/regenerate", json={"stage": "naming"})
    assert r.json()["regenerated"] == ["naming", "narrative", "news"]
    payload = client.get(f"/api/worlds/{wid}").json()
    assert payload["entities"]["countries"][0]["name"] == "Testland", "user renames survive regeneration"

    assert client.post(f"/api/worlds/{wid}/lore/country/0").status_code == 503
    # a town plan still opens after the world itself was dropped from memory while its payload stayed cached
    import app.main as main
    town = next(s["id"] for s in payload["entities"]["settlements"] if s.get("ruined") is None)
    main._world_cache.clear()
    assert client.get(f"/api/worlds/{wid}/cities/{town}").status_code == 200
    assert any(w["id"] == wid for w in client.get("/api/worlds").json())
    assert client.delete(f"/api/worlds/{wid}").status_code == 200
    assert client.get(f"/api/worlds/{wid}").status_code == 404


def test_fact_checker_flags_inventions(world):
    from app.llm import build_fact_sheet, validate
    from worldgen.payload import build_payload

    payload = build_payload(world, "t")
    cid = next(c["id"] for c in payload["entities"]["countries"] if c["ended"] is None)
    sheet = build_fact_sheet(payload, "country", cid)
    founded = payload["entities"]["countries"][cid]["founded"]

    faithful = f"[[country:{cid}]] was founded in {founded}."
    assert validate(faithful, sheet)["ok"]

    invented = f"[[country:{cid}]] was founded in 9876 under Queen Zorbaxa of [[country:9999]]."
    report = validate(invented, sheet)
    assert not report["ok"]
    assert 9876 in report["unsupported_numbers"]
    assert "country:9999" in report["unknown_entities"]
    assert "Zorbaxa" in report["unrecognised_names"]
