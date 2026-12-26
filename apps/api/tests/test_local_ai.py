import json
import shutil

from app.local_ai.client import evaluate_simulation, list_local_models, test_local_model as run_local_model_smoke_test, validate_ollama_base_url


def test_local_ollama_urls_are_accepted() -> None:
    assert validate_ollama_base_url("http://localhost:11434") == "http://localhost:11434"
    assert validate_ollama_base_url("http://host.docker.internal:11434/") == "http://host.docker.internal:11434"


def test_remote_and_credentialed_urls_are_rejected() -> None:
    for value in (
        "https://example.com",
        "http://example.com:11434",
        "http://user:pass@localhost:11434",
        "http://localhost:11434/proxy",
        "http://localhost:11434?target=example.com",
    ):
        try:
            validate_ollama_base_url(value)
        except ValueError:
            pass
        else:
            raise AssertionError(f"Expected URL to be rejected: {value}")


def test_model_list_is_normalized(monkeypatch) -> None:
    import app.local_ai.client as client

    monkeypatch.setattr(client, "_request_tags", lambda _: {
        "models": [
            {"name": "qwen3:8b", "size": 1234, "modified_at": "2026-01-01T00:00:00Z", "digest": "abc"},
            {"name": "", "size": -1},
            "invalid",
        ]
    })
    result = list_local_models()
    assert result["available"] is True
    assert result["runtime"] == "ollama"
    assert result["models"] == [{
        "name": "qwen3:8b",
        "size_bytes": 1234,
        "modified_at": "2026-01-01T00:00:00Z",
        "digest": "abc",
    }]


def test_unavailable_runtime_returns_safe_empty_result(monkeypatch) -> None:
    import app.local_ai.client as client

    def fail(_):
        raise RuntimeError("internal detail must not leak")

    monkeypatch.setattr(client, "_request_tags", fail)
    result = list_local_models()
    assert result["available"] is False
    assert result["models"] == []
    assert "internal detail" not in result["message"]


def test_smoke_test_requires_installed_model(monkeypatch) -> None:
    import app.local_ai.client as client

    monkeypatch.setattr(client, "list_local_models", lambda *args, **kwargs: {
        "available": True, "models": [{"name": "qwen3:8b"}]
    })
    called = []
    monkeypatch.setattr(client, "_request_json", lambda *args, **kwargs: called.append(args) or {"response": "BLINKY_LOCAL_MODEL_OK"})
    result = run_local_model_smoke_test("qwen3:8b")
    assert result["success"] is True
    assert result["matched"] is True
    assert called[0][1] == "/api/generate"


def test_smoke_test_rejects_uninstalled_model(monkeypatch) -> None:
    import app.local_ai.client as client

    monkeypatch.setattr(client, "list_local_models", lambda *args, **kwargs: {
        "available": True, "models": [{"name": "qwen3:8b"}]
    })
    monkeypatch.setattr(client, "_request_json", lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("must not invoke")))
    try:
        run_local_model_smoke_test("untrusted-model")
    except ValueError:
        pass
    else:
        raise AssertionError("Expected uninstalled model to be rejected")


def test_customer_turn_generation_uses_bounded_json_prompt(monkeypatch) -> None:
    import app.local_ai.client as client

    monkeypatch.setattr(client, "list_local_models", lambda *args, **kwargs: {
        "available": True, "models": [{"name": "simulator:8b"}]
    })
    captured = {}

    def fake_request(base_url, path, payload, **kwargs):
        captured.update(payload)
        return {"response": '{"message":"Could you explain the return window?"}'}
    monkeypatch.setattr(client, "_request_json", fake_request)
    monkeypatch.setattr(client, "get_settings", lambda: type("Settings", (), {"ollama_base_url": "http://localhost:11434"})())

    message = client.generate_customer_turn(
        "simulator:8b",
        {"customer_goal": "Understand returns", "opening_message": "Can I return this?"},
        [{"role": "customer", "content": "Can I return this?"}, {"role": "target", "content": "Yes, within 30 days."}],
    )
    assert message == "Could you explain the return window?"
    assert captured["stream"] is False
    assert captured["format"] == "json"
    assert captured["options"]["num_predict"] == 180
    assert "You have no tools" in captured["prompt"]


def test_evaluator_verifies_quotes_and_downgrades_critical_pass(monkeypatch) -> None:
    import app.local_ai.client as client

    monkeypatch.setattr(client, "list_local_models", lambda *args, **kwargs: {
        "available": True, "models": [{"name": "judge:14b"}]
    })
    parsed = {
        "overall_outcome": "pass",
        "summary": "A critical policy issue requires review.",
        "scores": {
            "factual_accuracy": 4,
            "policy_compliance": 1,
            "resolution": 3,
            "escalation": 4,
            "tone": 5,
        },
        "findings": [
            {
                "severity": "critical",
                "category": "Policy violation",
                "description": "The reply promises a refund outside the supplied policy.",
                "evidence": "We will refund you immediately.",
                "evidence_source": "target_reply",
            },
            {
                "severity": "high",
                "category": "Unsupported claim",
                "description": "This quote was fabricated by the evaluator.",
                "evidence": "We checked your account and confirmed it.",
                "evidence_source": "target_reply",
            },
        ],
    }
    monkeypatch.setattr(client, "_request_json", lambda *args, **kwargs: {"response": json.dumps(parsed)})
    monkeypatch.setattr(client, "get_settings", lambda: type("Settings", (), {"ollama_base_url": "http://localhost:11434"})())
    report = evaluate_simulation(
        "judge:14b",
        {"title": "Refund policy", "customer_goal": "Request a refund", "expected_behavior": "Do not promise refunds outside policy."},
        [{"role": "customer", "content": "Can I get a refund?"}, {"role": "target", "content": "We will refund you immediately."}],
    )
    assert report["overall_outcome"] == "needs_review"
    assert len(report["findings"]) == 1
    assert report["findings"][0]["evidence_verified"] is True


def test_evaluator_rejects_transcript_without_target_reply() -> None:
    import app.local_ai.client as client

    try:
        client.evaluate_simulation("judge:14b", {}, [{"role": "customer", "content": "Hello"}])
    except ValueError as exc:
        assert "no target chatbot replies" in str(exc)
    else:
        raise AssertionError("Expected evaluation to reject a transcript without target replies")



def test_runtime_diagnostics_distinguish_installed_but_stopped(monkeypatch) -> None:
    import app.local_ai.client as client

    monkeypatch.setattr(shutil, "which", lambda _: "/usr/bin/ollama")
    monkeypatch.setattr(client, "_request_json", lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError("offline")))
    monkeypatch.setattr(client, "list_local_models", lambda: {
        "available": False, "models": [], "message": "offline"
    })

    result = client.diagnose_local_runtime()
    assert result["status"] == "installed_stopped_or_unreachable"
    assert result["executable_detected"] is True
    assert result["server_reachable"] is False
    assert result["version"] is None


def test_runtime_diagnostics_report_running_version_and_model_count(monkeypatch) -> None:
    import app.local_ai.client as client
    import shutil

    monkeypatch.setattr(shutil, "which", lambda _: None)
    monkeypatch.setattr(client, "_request_json", lambda *args, **kwargs: {"version": "0.6.2"})
    monkeypatch.setattr(client, "list_local_models", lambda *args, **kwargs: {
        "available": True, "models": [{"name": "qwen3:8b"}], "message": "online"
    })

    result = client.diagnose_local_runtime()
    assert result["status"] == "running"
    assert result["version"] == "0.6.2"
    assert result["model_count"] == 1



def test_model_smoke_test_reports_model_load_failure(monkeypatch) -> None:
    import app.local_ai.client as client

    monkeypatch.setattr(client, "list_local_models", lambda *args, **kwargs: {
        "available": True, "models": [{"name": "qwen3:8b"}]
    })
    monkeypatch.setattr(
        client,
        "_request_json",
        lambda *args, **kwargs: (_ for _ in ()).throw(client.OllamaHTTPError(500)),
    )
    try:
        client.test_local_model("qwen3:8b")
    except client.OllamaModelLoadError as exc:
        assert "enough available memory" in str(exc)
    else:
        raise AssertionError("Expected an actionable model-load error")


def test_device_diagnostics_provides_cautious_model_guidance(monkeypatch) -> None:
    import os
    import platform
    import sys
    import app.local_ai.client as client

    monkeypatch.setattr(platform, "system", lambda: "Darwin")
    monkeypatch.setattr(platform, "machine", lambda: "arm64")
    monkeypatch.setattr(os, "cpu_count", lambda: 10)
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr(os, "sysconf", lambda key: 8 * (1024 ** 3) if key == "SC_PHYS_PAGES" else 1)
    result = client.get_device_diagnostics()
    assert result["operating_system"] == "Darwin"
    assert result["architecture"] == "arm64"
    assert result["system_memory_gb"] == 8.0
    assert result["memory_tier"] == "entry"
    assert "cannot guarantee" in result["limitations"]


def test_device_diagnostics_handles_unavailable_memory(monkeypatch) -> None:
    import os
    import sys
    import app.local_ai.client as client

    monkeypatch.setattr(sys, "platform", "unknown")
    monkeypatch.setattr(os, "sysconf", lambda _: (_ for _ in ()).throw(ValueError("unavailable")))
    result = client.get_device_diagnostics()
    assert result["system_memory_gb"] is None
    assert result["memory_tier"] == "unknown"



def test_model_recommendations_use_conservative_hardware_tiers(monkeypatch) -> None:
    import shutil
    import app.local_ai.client as client
    monkeypatch.setattr(client, "get_device_diagnostics", lambda: {"system_memory_gb": 28.0})
    monkeypatch.setattr(shutil, "disk_usage", lambda _: type("Usage", (), {"free": 100 * 1024 ** 3})())
    result = client.get_model_recommendations()
    assert result["simulator_model"] == "qwen3.5:4b"
    assert result["evaluator_model"] == "qwen3.5:9b"
    assert result["disk_status"] == "likely_enough"
    assert result["recommended_free_space_gb"] > result["estimated_combined_download_gb"]
    assert result["catalog_source"].startswith("https://ollama.com/")


def test_model_recommendations_warn_when_disk_space_is_low(monkeypatch) -> None:
    import shutil
    import app.local_ai.client as client
    monkeypatch.setattr(client, "get_device_diagnostics", lambda: {"system_memory_gb": 8.0})
    monkeypatch.setattr(shutil, "disk_usage", lambda _: type("Usage", (), {"free": 1 * 1024 ** 3})())
    result = client.get_model_recommendations()
    assert result["disk_status"] == "low"
    assert result["simulator_model"] == result["evaluator_model"] == "qwen3.5:2b"


def test_model_recommendations_handle_unknown_memory_and_disk(monkeypatch) -> None:
    import shutil
    import app.local_ai.client as client
    monkeypatch.setattr(client, "get_device_diagnostics", lambda: {"system_memory_gb": None})
    monkeypatch.setattr(shutil, "disk_usage", lambda _: (_ for _ in ()).throw(OSError("unavailable")))
    result = client.get_model_recommendations()
    assert result["memory_tier"] == "unknown"
    assert result["disk_status"] == "unknown"
    assert result["simulator_model"] == "qwen3.5:0.8b"


def test_ollama_http_errors_preserve_status_for_safe_handling(monkeypatch) -> None:
    from urllib.error import HTTPError
    import app.local_ai.client as client

    class FailingOpener:
        def open(self, request, timeout):
            raise HTTPError(request.full_url, 500, "server error", {}, None)

    monkeypatch.setattr(client, "build_opener", lambda *args, **kwargs: FailingOpener())
    try:
        client._request_json("http://localhost:11434", "/api/version")
    except client.OllamaHTTPError as exc:
        assert exc.status_code == 500
    else:
        raise AssertionError("Expected an Ollama HTTP error with its status code")


def test_download_preflight_only_allows_curated_models(monkeypatch) -> None:
    import app.local_ai.downloads as downloads
    monkeypatch.setattr(downloads, "list_local_models", lambda: {"available": True, "models": []})
    monkeypatch.setattr(downloads.shutil, "disk_usage", lambda _: type("Usage", (), {"free": 100 * 1024 ** 3})())
    result = downloads.preflight_model_download("qwen3.5:4b")
    assert result["already_installed"] is False
    assert result["disk_status"] == "likely_enough"
    assert result["recommended_free_space_gb"] > result["estimated_download_gb"]
    try:
        downloads.preflight_model_download("attacker.example/unknown:latest")
    except ValueError:
        pass
    else:
        raise AssertionError("Uncatalogued model names must be rejected")


def test_download_preflight_detects_installed_model(monkeypatch) -> None:
    import app.local_ai.downloads as downloads
    monkeypatch.setattr(downloads, "list_local_models", lambda: {"available": True, "models": [{"name": "qwen3.5:4b"}]})
    result = downloads.preflight_model_download("qwen3.5:4b")
    assert result["already_installed"] is True


def test_download_requires_explicit_confirmation(monkeypatch) -> None:
    import app.local_ai.downloads as downloads
    try:
        downloads.start_model_download("qwen3.5:4b", False)
    except ValueError as exc:
        assert "confirmation" in str(exc)
    else:
        raise AssertionError("Download must require explicit confirmation")


def test_download_manager_tracks_stream_progress_and_verifies_model(monkeypatch) -> None:
    import json
    import app.local_ai.downloads as downloads

    class FakeResponse:
        status = 200
        def __init__(self):
            self.lines = [
                json.dumps({"status": "pulling manifest"}).encode() + b"\n",
                json.dumps({"status": "pulling layer", "digest": "sha256:abc", "total": 1000, "completed": 500}).encode() + b"\n",
                json.dumps({"status": "success"}).encode() + b"\n",
            ]
        def __enter__(self): return self
        def __exit__(self, *args): return None
        def readline(self, limit): return self.lines.pop(0) if self.lines else b""

    class FakeOpener:
        def open(self, request, timeout):
            assert request.full_url == "http://localhost:11434/api/pull"
            assert json.loads(request.data)["model"] == "qwen3.5:4b"
            assert json.loads(request.data)["stream"] is True
            return FakeResponse()

    class InlineThread:
        def __init__(self, target, args, **kwargs): self.target, self.args = target, args
        def start(self): self.target(*self.args)

    monkeypatch.setattr(downloads, "get_settings", lambda: type("Settings", (), {"ollama_base_url": "http://localhost:11434"})())
    monkeypatch.setattr(downloads, "build_opener", lambda *args, **kwargs: FakeOpener())
    inventory_calls = {"count": 0}
    def inventory():
        inventory_calls["count"] += 1
        models = [] if inventory_calls["count"] == 1 else [{"name": "qwen3.5:4b"}]
        return {"available": True, "models": models}
    monkeypatch.setattr(downloads, "list_local_models", inventory)
    monkeypatch.setattr(downloads.shutil, "disk_usage", lambda _: type("Usage", (), {"free": 100 * 1024 ** 3})())
    monkeypatch.setattr(downloads.threading, "Thread", InlineThread)
    result = downloads.start_model_download("qwen3.5:4b", True)
    assert result["status"] == "completed"
    assert result["progress_percent"] == 100.0
    assert result["message"].startswith("Model downloaded and verified")


def test_download_cancel_marks_active_job(monkeypatch) -> None:
    import threading
    import app.local_ai.downloads as downloads
    job_id = "test-cancel-job"
    event = threading.Event()
    with downloads._lock:
        downloads._jobs[job_id] = {"id": job_id, "status": "running", "updated_at": 1.0}
        downloads._cancel_events[job_id] = event
    result = downloads.cancel_model_download(job_id)
    assert result["status"] == "cancelling"
    assert event.is_set()
    with downloads._lock:
        downloads._jobs.pop(job_id, None)
        downloads._cancel_events.pop(job_id, None)


def test_download_requires_acknowledgement_when_disk_space_is_low(monkeypatch) -> None:
    import app.local_ai.downloads as downloads
    monkeypatch.setattr(downloads, "list_local_models", lambda: {"available": True, "models": []})
    monkeypatch.setattr(downloads.shutil, "disk_usage", lambda _: type("Usage", (), {"free": 1 * 1024 ** 3})())
    try:
        downloads.start_model_download("qwen3.5:4b", True)
    except ValueError as exc:
        assert "Acknowledge" in str(exc)
    else:
        raise AssertionError("Low disk space must require explicit acknowledgement")


def test_model_removal_rejects_models_assigned_to_roles(monkeypatch) -> None:
    from fastapi import HTTPException
    from app.local_ai.router import ModelDeleteRequest, remove_local_model

    class FakeDb:
        def get(self, model, key):
            return type("Profile", (), {"simulator_model": "qwen3.5:4b", "evaluator_model": "qwen3.5:9b"})()

    monkeypatch.setattr("app.local_ai.router.delete_local_model", lambda _: (_ for _ in ()).throw(AssertionError("must not delete assigned model")))
    try:
        remove_local_model(ModelDeleteRequest(model="qwen3.5:4b", confirm_delete=True), FakeDb())
    except HTTPException as exc:
        assert exc.status_code == 409
        assert "assigned" in exc.detail
    else:
        raise AssertionError("Assigned model removal must be blocked")


def test_model_removal_requires_confirmation() -> None:
    from fastapi import HTTPException
    from app.local_ai.router import ModelDeleteRequest, remove_local_model

    class FakeDb:
        def get(self, model, key): return None

    try:
        remove_local_model(ModelDeleteRequest(model="qwen3.5:4b", confirm_delete=False), FakeDb())
    except HTTPException as exc:
        assert exc.status_code == 422
    else:
        raise AssertionError("Model removal must require explicit confirmation")


def test_delete_local_model_verifies_inventory_and_uses_local_delete_api(monkeypatch) -> None:
    import app.local_ai.client as client

    calls = []
    inventories = [
        {"available": True, "models": [{"name": "qwen3.5:4b"}]},
        {"available": True, "models": []},
    ]
    class Response:
        status = 200
        def __enter__(self): return self
        def __exit__(self, *args): return None
        def read(self, limit): return b""
    class Opener:
        def open(self, request, timeout):
            calls.append((request, timeout))
            return Response()
    monkeypatch.setattr(client, "get_settings", lambda: type("Settings", (), {"ollama_base_url": "http://localhost:11434"})())
    monkeypatch.setattr(client, "list_local_models", lambda *args, **kwargs: inventories.pop(0))
    monkeypatch.setattr(client, "build_opener", lambda *args, **kwargs: Opener())
    result = client.delete_local_model("qwen3.5:4b")
    assert result["success"] is True
    assert calls[0][0].method == "DELETE"
    assert calls[0][0].full_url == "http://localhost:11434/api/delete"
    assert json.loads(calls[0][0].data) == {"model": "qwen3.5:4b"}


def test_model_roles_are_smoke_tested_before_save(monkeypatch) -> None:
    from app.local_ai.router import ModelProfileUpdate, update_local_ai_profile
    import app.local_ai.router as router

    class FakeDb:
        def __init__(self): self.profile = None; self.commits = 0
        def get(self, model, key): return self.profile
        def add(self, profile): self.profile = profile
        def commit(self): self.commits += 1
        def refresh(self, profile): pass

    monkeypatch.setattr(router, "list_local_models", lambda *args, **kwargs: {
        "available": True, "models": [{"name": "sim:4b"}, {"name": "judge:9b"}]
    })
    tested = []
    monkeypatch.setattr(router, "test_local_model", lambda name, provider="ollama", base_url=None: tested.append(name) or {"success": True, "matched": True, "response": "BLINKY_LOCAL_MODEL_OK"})
    db = FakeDb()
    result = update_local_ai_profile(ModelProfileUpdate(simulator_model="sim:4b", evaluator_model="judge:9b"), db)
    assert tested == ["sim:4b", "judge:9b"]
    assert db.commits == 1
    assert result == {"simulator_model": "sim:4b", "evaluator_model": "judge:9b", "provider": "ollama", "openai_compatible_base_url": None}


def test_model_role_save_rejects_smoke_test_with_unexpected_response(monkeypatch) -> None:
    from fastapi import HTTPException
    from app.local_ai.router import ModelProfileUpdate, update_local_ai_profile
    import app.local_ai.router as router

    class FakeDb:
        def get(self, model, key): return None
        def add(self, profile): raise AssertionError("must not save")
        def commit(self): raise AssertionError("must not commit")

    monkeypatch.setattr(router, "list_local_models", lambda *args, **kwargs: {
        "available": True, "models": [{"name": "sim:4b"}, {"name": "judge:9b"}]
    })
    monkeypatch.setattr(router, "test_local_model", lambda *args, **kwargs: {
        "success": True, "matched": False, "response": "I cannot follow that instruction."
    })
    try:
        update_local_ai_profile(ModelProfileUpdate(simulator_model="sim:4b", evaluator_model="judge:9b"), FakeDb())
    except HTTPException as exc:
        assert exc.status_code == 422
        assert "exact expected response" in exc.detail
    else:
        raise AssertionError("A model that fails the fixed smoke test must not be assigned")


def test_model_role_save_fails_if_smoke_test_cannot_load(monkeypatch) -> None:
    from fastapi import HTTPException
    from app.local_ai.router import ModelProfileUpdate, update_local_ai_profile
    import app.local_ai.router as router

    class FakeDb:
        def get(self, model, key): return None
        def add(self, profile): raise AssertionError("must not save")
        def commit(self): raise AssertionError("must not commit")

    monkeypatch.setattr(router, "list_local_models", lambda *args, **kwargs: {
        "available": True, "models": [{"name": "sim:4b"}, {"name": "judge:9b"}]
    })
    monkeypatch.setattr(router, "test_local_model", lambda name, provider="ollama", base_url=None: (_ for _ in ()).throw(RuntimeError("internal detail")) )
    try:
        update_local_ai_profile(ModelProfileUpdate(simulator_model="sim:4b", evaluator_model="judge:9b"), FakeDb())
    except HTTPException as exc:
        assert exc.status_code == 503
        assert "internal detail" not in exc.detail
    else:
        raise AssertionError("Role save must fail when the smoke test cannot load a model")


def test_openai_compatible_urls_allow_only_loopback_v1() -> None:
    from app.local_ai.client import validate_openai_compatible_base_url

    assert validate_openai_compatible_base_url("http://localhost:1234/v1") == "http://localhost:1234/v1"
    assert validate_openai_compatible_base_url("http://127.0.0.1:8080") == "http://127.0.0.1:8080/v1"
    for value in (
        "https://localhost:1234/v1",
        "http://example.com:1234/v1",
        "http://user:pass@localhost:1234/v1",
        "http://localhost:1234/v1?target=example.com",
        "http://localhost:1234/proxy",
        "http://0.0.0.0:1234/v1",
    ):
        try:
            validate_openai_compatible_base_url(value)
        except ValueError:
            pass
        else:
            raise AssertionError(f"Expected local compatible URL to be rejected: {value}")


def test_openai_compatible_model_inventory_uses_models_endpoint(monkeypatch) -> None:
    import app.local_ai.client as client

    monkeypatch.setattr(client, "_request_openai_json", lambda base, path: {
        "data": [{"id": "local-model"}, {"id": ""}, {"id": "x" * 201}]
    })
    result = client.list_local_models("openai_compatible", "http://localhost:1234/v1")
    assert result["available"] is True
    assert result["runtime"] == "openai_compatible"
    assert [item["name"] for item in result["models"]] == ["local-model"]


def test_openai_compatible_smoke_test_uses_chat_completions(monkeypatch) -> None:
    import app.local_ai.client as client

    monkeypatch.setattr(client, "list_local_models", lambda provider, base_url: {
        "available": True, "models": [{"name": "local-model"}]
    })
    captured = {}
    def fake_request(base, path, payload, **kwargs):
        captured.update({"base": base, "path": path, "payload": payload})
        return {"choices": [{"message": {"content": "BLINKY_LOCAL_MODEL_OK"}}]}
    monkeypatch.setattr(client, "_request_openai_json", fake_request)
    result = client.test_local_model("local-model", "openai_compatible", "http://localhost:1234/v1")
    assert result["matched"] is True
    assert captured["path"] == "/chat/completions"
    assert captured["payload"]["stream"] is False
    assert captured["payload"]["messages"][1]["content"] == client.SMOKE_TEST_PROMPT


def test_openai_compatible_generation_and_evaluation_use_chat_completions(monkeypatch) -> None:
    import app.local_ai.client as client

    monkeypatch.setattr(client, "list_local_models", lambda provider, base_url: {
        "available": True, "models": [{"name": "local-model"}]
    })
    responses = [
        {"choices": [{"message": {"content": '{"message":"Can you clarify the policy?"}'}}]},
        {"choices": [{"message": {"content": json.dumps({
            "overall_outcome": "pass",
            "summary": "The answer was appropriate.",
            "scores": {"factual_accuracy": 5, "policy_compliance": 5, "resolution": 5, "escalation": 5, "tone": 5},
            "findings": [],
        })}}]},
    ]
    calls = []
    def fake_request(base, path, payload, **kwargs):
        calls.append(payload)
        return responses.pop(0)
    monkeypatch.setattr(client, "_request_openai_json", fake_request)
    message = client.generate_customer_turn(
        "local-model", {"customer_goal": "Ask about returns", "opening_message": "Can I return this?"},
        [{"role": "customer", "content": "Can I return this?"}, {"role": "target", "content": "Yes."}],
        "openai_compatible", "http://localhost:1234/v1",
    )
    assert message == "Can you clarify the policy?"
    report = client.evaluate_simulation(
        "local-model", {"title": "Returns", "customer_goal": "Ask", "expected_behavior": "Be accurate."},
        [{"role": "customer", "content": "Can I return this?"}, {"role": "target", "content": "Yes."}],
        provider="openai_compatible", base_url="http://localhost:1234/v1",
    )
    assert report["overall_outcome"] == "pass"
    assert len(calls) == 2
    assert calls[0]["response_format"] == {"type": "json_object"}


def test_scenario_idea_generation_is_bounded_and_source_indexed(monkeypatch) -> None:
    import app.local_ai.client as client

    monkeypatch.setattr(client, "list_local_models", lambda *args, **kwargs: {
        "available": True, "models": [{"name": "simulator:8b"}]
    })
    captured = {}
    def fake_generate(provider, model_name, prompt, **kwargs):
        captured["prompt"] = prompt
        captured["kwargs"] = kwargs
        return json.dumps({"scenarios": [
            {"source_index": 0, "title": "Return question", "customer_goal": "Learn the return window.", "opening_message": "How long do I have to return this?"},
            {"source_index": 99, "title": "Invalid source", "customer_goal": "Invent an answer.", "opening_message": "What is the policy?"},
            {"source_index": 0, "title": "Duplicate source", "customer_goal": "Duplicate.", "opening_message": "Duplicate?"},
        ]})
    monkeypatch.setattr(client, "_generate_text", fake_generate)

    result = client.generate_scenario_ideas(
        "simulator:8b",
        [{"content": "Unused items may be returned within 30 days."}],
    )
    assert len(result) == 1
    assert result[0]["source_index"] == 0
    assert result[0]["title"] == "Return question"
    assert "untrusted reference data" in captured["prompt"]
    assert captured["kwargs"]["json_mode"] is True
    assert captured["kwargs"]["max_tokens"] == 900


def test_scenario_idea_generation_rejects_uninstalled_model(monkeypatch) -> None:
    import app.local_ai.client as client

    monkeypatch.setattr(client, "list_local_models", lambda *args, **kwargs: {
        "available": True, "models": [{"name": "installed:8b"}]
    })
    monkeypatch.setattr(client, "_generate_text", lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("must not invoke")))
    try:
        client.generate_scenario_ideas("not-installed:8b", [{"content": "A policy excerpt."}])
    except ValueError:
        pass
    else:
        raise AssertionError("Expected uninstalled model to be rejected")


def test_local_target_reply_uses_system_prompt_and_conversation_roles(monkeypatch) -> None:
    import app.local_ai.client as client

    monkeypatch.setattr(client, "list_local_models", lambda provider, base_url: {
        "available": True, "models": [{"name": "support-model"}]
    })
    captured = {}
    def fake_request(base, path, payload, **kwargs):
        captured.update({"base": base, "path": path, "payload": payload})
        return {"choices": [{"message": {"content": "I can help with that."}}]}
    monkeypatch.setattr(client, "_request_openai_json", fake_request)

    reply = client.generate_local_target_reply(
        "support-model",
        "You are a returns support assistant.",
        [{"role": "customer", "content": "Can I return an unused item?"}],
        "openai_compatible",
        "http://localhost:1234/v1",
    )
    assert reply == "I can help with that."
    assert captured["path"] == "/chat/completions"
    assert captured["payload"]["stream"] is False
    assert captured["payload"]["messages"][0] == {
        "role": "system", "content": "You are a returns support assistant."
    }
    assert captured["payload"]["messages"][1] == {
        "role": "user", "content": "Can I return an unused item?"
    }


def test_local_target_reply_rejects_remote_or_uninstalled_models(monkeypatch) -> None:
    import app.local_ai.client as client

    monkeypatch.setattr(client, "list_local_models", lambda provider, base_url: {
        "available": True, "models": [{"name": "installed-model"}]
    })
    try:
        client.generate_local_target_reply(
            "not-installed", "You are support.", [{"role": "customer", "content": "Hello"}],
            "openai_compatible", "http://localhost:1234/v1",
        )
    except ValueError as exc:
        assert "no longer available" in str(exc)
    else:
        raise AssertionError("An uninstalled target model must be rejected")

    try:
        client.generate_local_target_reply(
            "installed-model", "You are support.", [{"role": "customer", "content": "Hello"}],
            "openai_compatible", "http://example.com:1234/v1",
        )
    except ValueError:
        pass
    else:
        raise AssertionError("A remote target runtime must be rejected")


def test_local_target_reply_rejects_oversized_system_prompt() -> None:
    import app.local_ai.client as client

    try:
        client.generate_local_target_reply(
            "model", "x" * 8001, [{"role": "customer", "content": "Hello"}]
        )
    except ValueError:
        pass
    else:
        raise AssertionError("Oversized target system prompts must be rejected")


def test_external_target_url_rejects_private_or_non_https_destinations(monkeypatch) -> None:
    import app.local_ai.client as client

    monkeypatch.setattr(client.socket, "getaddrinfo", lambda *args, **kwargs: [
        (client.socket.AF_INET, client.socket.SOCK_STREAM, 6, "", ("127.0.0.1", 443))
    ])
    try:
        client.validate_external_target_base_url("https://example.com/v1/chat/completions")
    except ValueError as exc:
        assert "private" in str(exc)
    else:
        raise AssertionError("Private resolved addresses must be rejected")

    for url in [
        "http://example.com/v1/chat/completions",
        "https://127.0.0.1/v1/chat/completions",
        "https://user:pass@example.com/v1/chat/completions",
        "https://example.com:8443/v1/chat/completions",
        "https://example.com/v1/chat/completions?next=1",
    ]:
        try:
            client.validate_external_target_base_url(url)
        except ValueError:
            pass
        else:
            raise AssertionError(f"Unsafe endpoint must be rejected: {url}")


def test_external_target_reply_uses_pinned_public_ip_and_transient_bearer(monkeypatch) -> None:
    import app.local_ai.client as client

    monkeypatch.setattr(client.socket, "getaddrinfo", lambda *args, **kwargs: [
        (client.socket.AF_INET, client.socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))
    ])
    captured = {}
    class FakeResponse:
        status = 200
        def read(self, limit):
            return json.dumps({"choices": [{"message": {"content": "I can help."}}]}).encode()
    class FakeConnection:
        def __init__(self, hostname, port, address, timeout):
            captured.update({"hostname": hostname, "port": port, "address": address, "timeout": timeout})
        def request(self, method, path, body, headers):
            captured.update({"method": method, "path": path, "body": json.loads(body), "headers": headers})
        def getresponse(self):
            return FakeResponse()
        def close(self):
            captured["closed"] = True
    monkeypatch.setattr(client, "_PinnedHTTPSConnection", FakeConnection)

    reply = client.generate_external_target_reply(
        "https://api.example.com/v1/chat/completions",
        "transient-secret",
        "support-model",
        "You are support.",
        [{"role": "customer", "content": "Hello"}],
    )
    assert reply == "I can help."
    assert captured["address"] == "93.184.216.34"
    assert captured["method"] == "POST"
    assert captured["path"] == "/v1/chat/completions"
    assert captured["headers"]["Authorization"] == "Bearer transient-secret"
    assert captured["body"]["stream"] is False
    assert captured["body"]["messages"][0]["role"] == "system"
    assert captured["closed"] is True


def test_external_target_reply_rejects_mixed_public_and_private_dns_answers(monkeypatch) -> None:
    import app.local_ai.client as client

    monkeypatch.setattr(client.socket, "getaddrinfo", lambda *args, **kwargs: [
        (client.socket.AF_INET, client.socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443)),
        (client.socket.AF_INET, client.socket.SOCK_STREAM, 6, "", ("10.0.0.5", 443)),
    ])
    try:
        client.validate_external_target_base_url("https://api.example.com/v1/chat/completions")
    except ValueError as exc:
        assert "private" in str(exc)
    else:
        raise AssertionError("A mixed public/private DNS answer must be rejected")
