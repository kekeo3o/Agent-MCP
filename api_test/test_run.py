"""Exercise the CLI and catalog through the real SDK with offline HTTP fixtures."""

import json
import sys

import httpx
import pytest

from api_test import run


def test_live_access_requires_opt_in(monkeypatch, tmp_path):
    monkeypatch.setattr(run, "HERE", tmp_path)
    monkeypatch.setattr(sys, "argv", ["run", "--catalog-only"])
    with pytest.raises(SystemExit) as error:
        run.main()
    assert error.value.code == 2
    assert not (tmp_path / "runs").exists()


@pytest.fixture
def catalog_run(monkeypatch, tmp_path):
    here = tmp_path / "api_test"
    here.mkdir()
    for path in (here / "run.py", here / "probe.py", tmp_path / "requirements.lock.txt"):
        path.write_text("offline fixture", encoding="utf-8")
    monkeypatch.setattr(run, "HERE", here)
    monkeypatch.setattr(run, "BASE_URL", "https://offline.invalid/v1")
    monkeypatch.setenv("PCL_API_KEY", "offline-credential-marker")

    def invoke(status, body, *arguments):
        requests = []

        def handle(request):
            requests.append((request.method, str(request.url)))
            return httpx.Response(status, json=body, request=request)

        transport = httpx.MockTransport(handle)
        monkeypatch.setattr(httpx.HTTPTransport, "handle_request", lambda self, req: transport.handle_request(req))
        monkeypatch.setattr(sys, "argv", ["run", "--allow-real", *arguments])
        code = run.main()
        assert requests == [("GET", "https://offline.invalid/v1/models")]
        (directory,) = (here / "runs").iterdir()
        results = {}
        for path in directory.glob("*.json"):
            trace = path.read_text(encoding="utf-8")
            assert "offline-credential-marker" not in trace
            results[path.name] = json.loads(trace)
        return code, results

    return invoke


def test_catalog_only_preserves_all_models_and_has_no_inference(catalog_run):
    ids = ["DeepSeek-V4-Pro", "Qwen4-35B-A3B", "Experimental-Language"]
    body = {"object": "list", "data": [
        {"id": identifier, "created": 0, "object": "model", "owned_by": "fixture"}
        for identifier in ids
    ]}
    code, results = catalog_run(200, body, "--catalog-only")
    assert code == 0
    assert set(results) == {"run.json", "catalog.json"}
    catalog = results["catalog.json"]
    assert catalog["response"] == body
    assert catalog["families"] == {"DeepSeek": ids[:1], "Qwen": ids[1:2], "Other": ids[2:]}
    assert catalog["http_status"] == 200
    assert catalog["latency_ms"] >= 0


def test_absent_model_never_reaches_inference(catalog_run):
    code, results = catalog_run(200, {"object": "list", "data": []}, "--models", "missing")
    assert code == 0
    row = results["model_01.json"]
    assert row["model"] == "missing"
    assert row["error"] == "absent_from_catalog"
    assert row["stages"] == {}


def test_catalog_auth_error_stops_and_redacts_echo(catalog_run):
    body = {"error": {"message": "Invalid token offline-credential-marker"}}
    code, results = catalog_run(401, body)
    assert code == 1
    assert set(results) == {"run.json", "catalog.json"}
    assert results["catalog.json"]["http_status"] == 401
    assert "Invalid token" in results["catalog.json"]["error"]
