"""Explicit, bounded Ollama model downloads with progress and cancellation.

Only exact model IDs in the curated recommendation catalogue may be pulled.
Downloads are started only by an explicit API request from the local UI.
"""
import json
import secrets
import shutil
import threading
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener

from app.core.config import get_settings
from app.local_ai.client import (
    MODEL_RECOMMENDATION_CATALOG,
    _NoRedirect,
    list_local_models,
    validate_ollama_base_url,
)

MAX_PROGRESS_LINE_BYTES = 64_000
MAX_DOWNLOAD_LAYERS = 256
DOWNLOAD_SOCKET_TIMEOUT_SECONDS = 20
TERMINAL_JOB_RETENTION_SECONDS = 30 * 60

_lock = threading.RLock()
_jobs: dict[str, dict] = {}
_cancel_events: dict[str, threading.Event] = {}
_active_job_id: str | None = None


def _model_entry(model_name: str) -> dict:
    if not isinstance(model_name, str) or model_name not in MODEL_RECOMMENDATION_CATALOG:
        raise ValueError("Choose a model from Blinky's approved recommendation list.")
    return MODEL_RECOMMENDATION_CATALOG[model_name]


def _prune_jobs_locked() -> None:
    now = time.time()
    for job_id, job in list(_jobs.items()):
        if job["status"] in {"completed", "cancelled", "failed"} and now - job["updated_at"] > TERMINAL_JOB_RETENTION_SECONDS:
            _jobs.pop(job_id, None)
            _cancel_events.pop(job_id, None)


def _disk_preflight(model_name: str) -> dict:
    item = _model_entry(model_name)
    required_gb = round(item["size_max_gb"] * 1.25 + 2.0, 1)
    try:
        free_gb = round(shutil.disk_usage(Path.home()).free / (1024 ** 3), 1)
    except (OSError, AttributeError):
        free_gb = None
    if free_gb is None:
        status = "unknown"
        warning = "Free space could not be measured. Check the drive used by Ollama before continuing."
    elif free_gb < required_gb:
        status = "low"
        warning = "The home-volume free space is below the recommended allowance. Continuing may fail if Ollama stores models on this volume."
    else:
        status = "likely_enough"
        warning = "The home volume appears to have enough space, including a safety margin."
    return {
        "model": model_name,
        "estimated_download_gb": item["size_max_gb"],
        "recommended_free_space_gb": required_gb,
        "home_volume_free_gb": free_gb,
        "disk_status": status,
        "warning": warning,
        "limitation": "This checks the volume containing the API user's home directory, not Ollama's actual model directory. A custom OLLAMA_MODELS location may be on another volume.",
    }


def preflight_model_download(model_name: str) -> dict:
    """Check allowlisted model and approximate disk capacity without starting a download."""
    _model_entry(model_name)
    inventory = list_local_models()
    if not inventory["available"]:
        raise RuntimeError("Ollama is unavailable. Start the local Ollama server and try again.")
    if any(item["name"] == model_name for item in inventory["models"]):
        return {**_disk_preflight(model_name), "already_installed": True}
    return {**_disk_preflight(model_name), "already_installed": False}


def _update_job(job_id: str, **changes) -> None:
    with _lock:
        job = _jobs.get(job_id)
        if job is None:
            return
        job.update(changes)
        job["updated_at"] = time.time()


def _run_pull(job_id: str, model_name: str, cancel_event: threading.Event) -> None:
    global _active_job_id
    try:
        settings = get_settings()
        url = validate_ollama_base_url(settings.ollama_base_url) + "/api/pull"
        request = Request(
            url,
            data=json.dumps({"model": model_name, "stream": True}).encode("utf-8"),
            headers={"Accept": "application/x-ndjson", "Content-Type": "application/json"},
            method="POST",
        )
        opener = build_opener(ProxyHandler({}), _NoRedirect())
        _update_job(job_id, status="running", message="Connecting to Ollama…")
        with opener.open(request, timeout=DOWNLOAD_SOCKET_TIMEOUT_SECONDS) as response:
            if response.status != 200:
                raise RuntimeError("Ollama could not start the model download.")
            layer_progress: dict[str, dict[str, int]] = {}
            while True:
                if cancel_event.is_set():
                    _update_job(job_id, status="cancelled", message="Download cancelled. Ollama may resume this download if you start it again.")
                    return
                raw = response.readline(MAX_PROGRESS_LINE_BYTES + 1)
                if not raw:
                    break
                if len(raw) > MAX_PROGRESS_LINE_BYTES:
                    raise RuntimeError("Ollama returned an oversized download progress record.")
                try:
                    record = json.loads(raw.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError):
                    raise RuntimeError("Ollama returned invalid download progress.") from None
                if not isinstance(record, dict):
                    continue
                status_text = record.get("status")
                if isinstance(status_text, str):
                    status_text = status_text[:120]
                else:
                    status_text = "Downloading model…"
                digest = record.get("digest")
                total = record.get("total")
                completed = record.get("completed")
                if isinstance(digest, str) and len(digest) <= 160:
                    if digest not in layer_progress and len(layer_progress) >= MAX_DOWNLOAD_LAYERS:
                        raise RuntimeError("Ollama returned too many download layers.")
                    prior = layer_progress.get(digest, {"total": 0, "completed": 0})
                    safe_total = total if isinstance(total, int) and not isinstance(total, bool) and total >= 0 else prior["total"]
                    safe_completed = completed if isinstance(completed, int) and not isinstance(completed, bool) and completed >= 0 else prior["completed"]
                    layer_progress[digest] = {"total": safe_total, "completed": min(safe_completed, safe_total) if safe_total else safe_completed}
                total_bytes = sum(item["total"] for item in layer_progress.values())
                completed_bytes = sum(item["completed"] for item in layer_progress.values())
                percent = round(completed_bytes * 100 / total_bytes, 1) if total_bytes else None
                _update_job(
                    job_id,
                    message=status_text,
                    total_bytes=total_bytes or None,
                    completed_bytes=completed_bytes,
                    progress_percent=min(100.0, percent) if percent is not None else None,
                )
                if status_text.lower() == "success":
                    break
        if cancel_event.is_set():
            _update_job(job_id, status="cancelled", message="Download cancelled. Ollama may resume this download if you start it again.")
            return
        inventory = list_local_models()
        if not inventory["available"] or not any(item["name"] == model_name for item in inventory["models"]):
            raise RuntimeError("Ollama finished the transfer, but Blinky could not verify the installed model.")
        _update_job(job_id, status="completed", message="Model downloaded and verified in the local Ollama inventory.", progress_percent=100.0)
    except HTTPError as error:
        if cancel_event.is_set():
            _update_job(job_id, status="cancelled", message="Download cancelled. Ollama may resume this download if you start it again.")
        else:
            _update_job(job_id, status="failed", message=f"Ollama rejected the download request (HTTP {error.code}).")
    except (URLError, TimeoutError, OSError):
        if cancel_event.is_set():
            _update_job(job_id, status="cancelled", message="Download cancelled. Ollama may resume this download if you start it again.")
        else:
            _update_job(job_id, status="failed", message="The download connection failed. Check Ollama and your internet connection, then retry.")
    except (RuntimeError, ValueError):
        _update_job(job_id, status="failed", message="The download could not be completed safely. Check Ollama and retry.")
    except Exception:
        _update_job(job_id, status="failed", message="An unexpected local download error occurred.")
    finally:
        with _lock:
            if _active_job_id == job_id:
                _active_job_id = None


def start_model_download(model_name: str, confirm_download: bool, acknowledge_disk_warning: bool = False) -> dict:
    """Start one explicit, allowlisted Ollama pull in a background thread."""
    global _active_job_id
    if confirm_download is not True:
        raise ValueError("Explicit download confirmation is required.")
    preflight = preflight_model_download(model_name)
    if preflight["already_installed"]:
        raise ValueError("This model is already installed.")
    if preflight["disk_status"] != "likely_enough" and acknowledge_disk_warning is not True:
        raise ValueError("Acknowledge the low or unknown disk-space warning before downloading.");
    with _lock:
        _prune_jobs_locked()
        if _active_job_id is not None:
            active = _jobs.get(_active_job_id)
            if active and active["status"] in {"queued", "running", "cancelling"}:
                raise RuntimeError("Another model download is already active. Wait for it to finish or cancel it first.")
        job_id = secrets.token_urlsafe(18)
        now = time.time()
        _jobs[job_id] = {
            "id": job_id,
            "model": model_name,
            "status": "queued",
            "message": "Download queued.",
            "progress_percent": None,
            "completed_bytes": 0,
            "total_bytes": None,
            "disk_preflight": preflight,
            "created_at": now,
            "updated_at": now,
        }
        cancel_event = threading.Event()
        _cancel_events[job_id] = cancel_event
        _active_job_id = job_id
        thread = threading.Thread(target=_run_pull, args=(job_id, model_name, cancel_event), daemon=True, name="blinky-ollama-pull")
        thread.start()
        return dict(_jobs[job_id])


def get_model_download(job_id: str) -> dict:
    with _lock:
        _prune_jobs_locked()
        job = _jobs.get(job_id)
        if job is None:
            raise KeyError("Download job was not found or has expired.")
        return dict(job)


def cancel_model_download(job_id: str) -> dict:
    with _lock:
        job = _jobs.get(job_id)
        event = _cancel_events.get(job_id)
        if job is None or event is None:
            raise KeyError("Download job was not found or has expired.")
        if job["status"] in {"completed", "cancelled", "failed"}:
            return dict(job)
        event.set()
        job["status"] = "cancelling"
        job["message"] = "Cancellation requested. Waiting for Ollama to stop the transfer…"
        job["updated_at"] = time.time()
        return dict(job)
