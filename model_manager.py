"""Hugging Face GGUF catalogue and safe local model downloader.

Only public Hugging Face model metadata and GGUF files are supported. Downloads
are streamed to a temporary file and atomically renamed after validation.
"""
from __future__ import annotations

import os
import re
import shutil
import tempfile
from pathlib import Path
from typing import Callable
from urllib.parse import quote, urlparse

import requests

HF_API = "https://huggingface.co/api"
HF_HOST = "huggingface.co"
MAX_RESULTS = 50
MAX_METADATA_BYTES = 8 * 1024 * 1024
CHUNK_SIZE = 1024 * 1024


def validate_repo_id(repo_id: str) -> str:
    value = str(repo_id or "").strip()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,95}/[A-Za-z0-9][A-Za-z0-9_.-]{0,95}", value):
        raise ValueError("Invalid Hugging Face repository ID.")
    return value


def validate_gguf_filename(filename: str) -> str:
    value = str(filename or "").strip()
    if (not value or len(value) > 240 or value in {".", ".."}
            or "/" in value or "\\" in value or not value.casefold().endswith(".gguf")):
        raise ValueError("Choose a single GGUF filename from the repository.")
    return value


def search_gguf_models(query: str, limit: int = 20, timeout: float = 15) -> list[dict]:
    query = str(query or "").strip()
    if len(query) > 100:
        raise ValueError("Search text must be 100 characters or fewer.")
    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= MAX_RESULTS:
        raise ValueError("Result limit is outside the supported range.")
    response = requests.get(
        f"{HF_API}/models",
        params={"search": query, "filter": "gguf", "sort": "downloads",
                "direction": "-1", "limit": limit},
        headers={"Accept": "application/json"},
        timeout=timeout,
    )
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, list):
        raise ValueError("Hugging Face returned an invalid model catalogue.")
    results = []
    for item in payload[:limit]:
        if not isinstance(item, dict):
            continue
        repo_id = item.get("id")
        if not isinstance(repo_id, str):
            continue
        try:
            repo_id = validate_repo_id(repo_id)
        except ValueError:
            continue
        downloads = item.get("downloads", 0)
        results.append({
            "id": repo_id,
            "downloads": downloads if isinstance(downloads, int) and not isinstance(downloads, bool) else 0,
            "likes": item.get("likes", 0) if isinstance(item.get("likes", 0), int) else 0,
        })
    return results


def list_gguf_files(repo_id: str, timeout: float = 15) -> list[dict]:
    repo_id = validate_repo_id(repo_id)
    response = requests.get(
        f"{HF_API}/models/{quote(repo_id, safe='/')}/tree/main",
        params={"recursive": "true", "expand": "false"},
        headers={"Accept": "application/json"},
        timeout=timeout,
    )
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, list):
        raise ValueError("Hugging Face returned an invalid repository file list.")
    files = []
    for item in payload:
        if not isinstance(item, dict) or item.get("type") == "directory":
            continue
        path = item.get("path")
        if not isinstance(path, str) or not path.casefold().endswith(".gguf"):
            continue
        # The download UI supports files at repository root only, avoiding path traversal.
        try:
            filename = validate_gguf_filename(path)
        except ValueError:
            continue
        size = item.get("size")
        if not isinstance(size, int) or isinstance(size, bool) or size <= 0:
            lfs = item.get("lfs")
            size = lfs.get("size") if isinstance(lfs, dict) else None
        if not isinstance(size, int) or isinstance(size, bool) or size <= 0:
            size = None
        files.append({"filename": filename, "size": size})
    return sorted(files, key=lambda row: row["filename"].casefold())


def download_gguf(repo_id: str, filename: str, destination_dir: str | Path,
                  progress: Callable[[int, int | None], None] | None = None,
                  timeout: float = 30) -> Path:
    repo_id = validate_repo_id(repo_id)
    filename = validate_gguf_filename(filename)
    destination = Path(destination_dir).expanduser().resolve()
    destination.mkdir(parents=True, exist_ok=True)
    target = destination / filename
    if target.exists():
        raise FileExistsError(f"Model already exists: {target}")
    url = f"https://{HF_HOST}/{quote(repo_id, safe='/')}/resolve/main/{quote(filename)}"
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname != HF_HOST:
        raise ValueError("Model downloads must use the official Hugging Face HTTPS host.")
    response = requests.get(url, stream=True, allow_redirects=True, timeout=timeout)
    response.raise_for_status()
    final = urlparse(response.url)
    # Hugging Face redirects model blobs to its CDN; require HTTPS and a Hugging Face-owned host.
    if final.scheme != "https" or not (final.hostname == HF_HOST or
            (final.hostname and (final.hostname.endswith(".xethub.hf.co")
                                 or final.hostname.endswith(".hf.co")
                                 or final.hostname.endswith(".huggingface.co")))):
        response.close()
        raise ValueError("Hugging Face redirected the download to an untrusted host.")
    raw_length = response.headers.get("Content-Length")
    total = int(raw_length) if raw_length and raw_length.isdigit() else None
    free = shutil.disk_usage(destination).free
    if total is not None and total > free:
        response.close()
        raise OSError(f"Not enough free disk space: need {total:,} bytes, have {free:,}.")
    temporary_path = None
    received = 0
    try:
        with tempfile.NamedTemporaryFile(dir=destination, prefix=".model-", suffix=".part", delete=False) as handle:
            temporary_path = Path(handle.name)
            for chunk in response.iter_content(chunk_size=CHUNK_SIZE):
                if not chunk:
                    continue
                received += len(chunk)
                if received > free:
                    raise OSError("Download stopped because the available disk space was exhausted.")
                handle.write(chunk)
                if progress:
                    progress(received, total)
            handle.flush()
            os.fsync(handle.fileno())
        if received == 0:
            raise ValueError("The downloaded GGUF file was empty.")
        if total is not None and received != total:
            raise IOError(f"Incomplete download: received {received:,} of {total:,} bytes.")
        with temporary_path.open("rb") as verification:
            if verification.read(4) != b"GGUF":
                raise ValueError("Downloaded file does not have the GGUF file signature.")
        if target.exists():
            raise FileExistsError(f"Model appeared during download: {target}")
        os.replace(temporary_path, target)
        temporary_path = None
        return target
    finally:
        response.close()
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
