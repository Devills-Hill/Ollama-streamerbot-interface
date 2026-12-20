"""Hugging Face GGUF discovery, suitability guidance and resumable installation."""
from __future__ import annotations

import hashlib
import math
import os
import re
import shutil
import stat
import struct
import threading
import time
from pathlib import Path, PurePosixPath
from typing import Callable
from urllib.parse import quote, urljoin, urlparse

import requests

HF_API = "https://huggingface.co/api"
HF_HOST = "huggingface.co"
MAX_RESULTS = 50
CHUNK_SIZE = 1024 * 1024
TRUSTED_DOWNLOAD_HOSTS = {"huggingface.co"}


class DownloadCancelled(Exception):
    """Raised when the caller safely cancels a download; its partial file is retained."""


def normalize_hf_repo_reference(reference: str) -> str:
    """Accept a repository ID or a direct HTTPS Hugging Face model URL."""
    value = str(reference or "").strip()
    if not value:
        raise ValueError("Paste a Hugging Face repository URL or enter owner/model.")
    if "://" in value or value.casefold().startswith(("huggingface.co/", "www.huggingface.co/")):
        candidate = value if "://" in value else "https://" + value
        parsed = urlparse(candidate)
        if (parsed.scheme != "https" or parsed.hostname != HF_HOST
                or parsed.username or parsed.password or parsed.port not in (None, 443)
                or parsed.query or parsed.fragment):
            raise ValueError("Use a direct HTTPS URL from huggingface.co without query parameters.")
        parts = [part for part in parsed.path.split("/") if part]
        if len(parts) != 2:
            raise ValueError("Hugging Face URL must point directly to a model repository.")
        return validate_repo_id("/".join(parts))
    return validate_repo_id(value)


def validate_repo_id(repo_id: str) -> str:
    value = str(repo_id or "").strip()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,95}/[A-Za-z0-9][A-Za-z0-9_.-]{0,95}", value):
        raise ValueError("Invalid Hugging Face repository ID.")
    return value


def validate_repo_path(path: str) -> str:
    value = str(path or "").strip()
    parts = value.split("/")
    if (not value or len(value) > 500 or value.startswith("/") or "\\" in value
            or any(part in {"", ".", ".."} for part in parts)
            or not all(re.fullmatch(r"[A-Za-z0-9_.@+() -]{1,180}", part) for part in parts)
            or not value.casefold().endswith(".gguf")):
        raise ValueError("Repository path must be a safe relative GGUF path.")
    return value


def validate_gguf_filename(filename: str) -> str:
    value = str(filename or "").strip()
    if not value or len(value) > 240 or "/" in value or "\\" in value or value in {".", ".."} or not value.casefold().endswith(".gguf"):
        raise ValueError("Choose a valid GGUF filename.")
    return value


def _api_get(url: str, *, params=None, timeout=15):
    """GET Hugging Face metadata with bounded retries for transient service failures."""
    last_error = None
    for attempt in range(3):
        try:
            response = requests.get(
                url, params=params, headers={"Accept": "application/json"},
                timeout=timeout, allow_redirects=False,
            )
        except (requests.ConnectionError, requests.Timeout) as exc:
            last_error = exc
            if attempt == 2:
                raise
            time.sleep(0.5 * (attempt + 1))
            continue
        if response.status_code not in {429, 500, 502, 503, 504} or attempt == 2:
            return response
        try:
            retry_after = response.headers.get("Retry-After", "")
            try:
                delay = min(3.0, max(0.0, float(retry_after)))
            except (TypeError, ValueError):
                delay = 0.5 * (attempt + 1)
        finally:
            # A transient response is never returned to the caller; release it
            # even if inspecting a malformed response header itself fails.
            response.close()
        time.sleep(delay)
    if last_error:
        raise last_error
    raise requests.RequestException("Hugging Face API request failed after retries.")


def _json_get(url: str, *, params=None, timeout=15):
    response = _api_get(url, params=params, timeout=timeout)
    try:
        if 300 <= response.status_code < 400:
            raise ValueError("Hugging Face API returned an unexpected redirect.")
        if response.status_code == 404:
            raise LookupError("Repository or model revision is unavailable (not found or access revoked).")
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, (dict, list)):
            raise ValueError("Hugging Face returned invalid metadata.")
        return payload
    finally:
        response.close()


def get_model_details(repo_id: str, timeout: float = 15, revision: str | None = None) -> dict:
    repo_id = normalize_hf_repo_reference(repo_id)
    model_url = f"{HF_API}/models/{quote(repo_id, safe='/')}"
    # The Hub model-info API resolves branch names and tags to an immutable SHA
    # when the optional revision parameter is supplied. Keep metadata inspection
    # on the canonical endpoint without optional blob metadata.
    params = {"revision": revision} if revision else None
    data = _json_get(model_url, params=params, timeout=timeout)
    if not isinstance(data, dict):
        raise ValueError("Hugging Face returned invalid model metadata.")
    gated = data.get("gated", False)
    private = data.get("private", False)
    access = "gated" if gated else ("private" if private else "public")
    card = data.get("cardData") if isinstance(data.get("cardData"), dict) else {}
    license_id = card.get("license") or data.get("license")
    sha = data.get("sha")
    if not isinstance(sha, str) or not re.fullmatch(r"[0-9a-fA-F]{40}", sha):
        sha = None
    return {
        "id": repo_id, "access": access, "gated": bool(gated), "private": bool(private),
        "license": str(license_id)[:100] if license_id else "Not declared",
        "pipeline_tag": str(data.get("pipeline_tag") or "")[:100],
        "downloads": data.get("downloads", 0) if isinstance(data.get("downloads"), int) else 0,
        "likes": data.get("likes", 0) if isinstance(data.get("likes"), int) else 0,
        "sha": sha, "card": {k: str(v)[:2000] for k, v in card.items()
                               if k in {"license", "language", "base_model", "tags"} and isinstance(v, (str, list))},
        "description": str(card.get("description") or "")[:2000],
        "siblings": data.get("siblings", []) if isinstance(data.get("siblings"), list) else [],
    }


def search_gguf_models(query: str, limit: int = 20, timeout: float = 15) -> list[dict]:
    query = str(query or "").strip()
    if len(query) > 100 or not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= MAX_RESULTS:
        raise ValueError("Search text or result limit is outside the supported range.")
    payload = _json_get(f"{HF_API}/models", params={"search": query, "filter": "gguf",
                        "sort": "downloads", "direction": "-1", "limit": limit}, timeout=timeout)
    if not isinstance(payload, list):
        raise ValueError("Hugging Face returned an invalid model catalogue.")
    rows = []
    for item in payload[:limit]:
        if not isinstance(item, dict) or not isinstance(item.get("id"), str):
            continue
        try:
            repo_id = validate_repo_id(item["id"])
        except ValueError:
            continue
        rows.append({"id": repo_id, "downloads": item.get("downloads", 0)
                     if isinstance(item.get("downloads"), int) else 0,
                     "likes": item.get("likes", 0) if isinstance(item.get("likes"), int) else 0})
    return rows


def _tree_page(repo_id: str, revision: str, timeout: float):
    url = f"{HF_API}/models/{quote(repo_id, safe='/')}/tree/{quote(revision, safe='')}"
    params = {"recursive": "true", "limit": 1000}
    seen = set()
    rows = []
    for _ in range(100):
        if url in seen:
            raise ValueError("Hugging Face repeated a repository pagination URL.")
        seen.add(url)
        response = _api_get(url, params=params, timeout=timeout)
        try:
            if 300 <= response.status_code < 400:
                raise ValueError("Hugging Face repository API returned an unexpected redirect.")
            response.raise_for_status()
            payload = response.json()
            if not isinstance(payload, list):
                raise ValueError("Hugging Face returned an invalid repository file list.")
            next_url = response.links.get("next", {}).get("url")
        finally:
            response.close()
        rows.extend(payload)
        if not next_url:
            return rows
        try:
            parsed = urlparse(next_url)
            port = parsed.port
        except ValueError as exc:
            raise ValueError("Hugging Face returned an invalid pagination URL.") from exc
        if (parsed.scheme != "https" or parsed.hostname != HF_HOST
                or parsed.username or parsed.password or parsed.fragment
                or (port is not None and port != 443)):
            raise ValueError("Hugging Face returned an untrusted pagination URL.")
        url, params = next_url, None
    raise ValueError("Hugging Face repository listing exceeded the 100-page safety limit.")


def list_gguf_files(repo_id: str, timeout: float = 15, *, details: dict | None = None) -> list[dict]:
    """Return GGUF files, enriching canonical model-info siblings from the repo tree."""
    repo_id = normalize_hf_repo_reference(repo_id)
    details = details if details is not None else get_model_details(repo_id, timeout)
    revision = details.get("sha")
    if not isinstance(revision, str) or not re.fullmatch(r"[0-9a-fA-F]{7,64}", revision):
        raise ValueError("Could not resolve a stable repository revision.")
    siblings = details.get("siblings")
    if not isinstance(siblings, list):
        raise ValueError("Hugging Face did not return repository file metadata.")

    # The model-info endpoint is the source of truth for the file names. Its
    # default response intentionally omits per-file sizes and LFS metadata.
    files_by_path = {}
    for item in siblings:
        if not isinstance(item, dict):
            continue
        path = item.get("rfilename") or item.get("path")
        try:
            safe_path = validate_repo_path(path)
        except ValueError:
            continue
        # Model-info siblings also include README/config/tokenizer files.
        if not safe_path.casefold().endswith(".gguf"):
            continue
        lfs = item.get("lfs") if isinstance(item.get("lfs"), dict) else {}
        size = item.get("size")
        if not isinstance(size, int) or isinstance(size, bool) or size <= 0:
            size = lfs.get("size")
        if not isinstance(size, int) or isinstance(size, bool) or size <= 0:
            size = None
        files_by_path[safe_path] = {
            "filename": safe_path.rsplit("/", 1)[-1],
            "path": safe_path,
            "size": size,
            "sha256": _lfs_sha256(lfs),
            "revision": revision,
        }

    # The tree endpoint provides byte sizes and LFS object IDs. If it is
    # temporarily unavailable or rejects an optional tree query, retain the
    # valid sibling catalogue: inspection and file selection must still work,
    # with an honest "size unknown" estimate rather than a generic 502.
    needs_metadata = not files_by_path or any(row["size"] is None for row in files_by_path.values())
    if needs_metadata:
        try:
            tree_rows = _tree_page(repo_id, revision, timeout)
        except (requests.RequestException, ValueError, LookupError):
            tree_rows = []
        for item in tree_rows:
            if not isinstance(item, dict):
                continue
            path = item.get("path") or item.get("rfilename")
            try:
                safe_path = validate_repo_path(path)
            except ValueError:
                continue
            # Tree enrichment must never add non-model files to the catalogue.
            if not safe_path.casefold().endswith(".gguf"):
                continue
            lfs = item.get("lfs") if isinstance(item.get("lfs"), dict) else {}
            size = item.get("size")
            if not isinstance(size, int) or isinstance(size, bool) or size <= 0:
                size = lfs.get("size")
            if not isinstance(size, int) or isinstance(size, bool) or size <= 0:
                size = None
            previous = files_by_path.get(safe_path, {})
            files_by_path[safe_path] = {
                "filename": safe_path.rsplit("/", 1)[-1],
                "path": safe_path,
                "size": size if size is not None else previous.get("size"),
                "sha256": _lfs_sha256(lfs) or previous.get("sha256"),
                "revision": revision,
            }
    return sorted(files_by_path.values(), key=lambda row: row["path"].casefold())


def _lfs_sha256(lfs: dict) -> str | None:
    """Normalize Hugging Face LFS OIDs to a validated SHA-256 hex digest."""
    oid = lfs.get("sha256") or lfs.get("oid")
    if not isinstance(oid, str):
        return None
    checksum = oid.split(":", 1)[1].lower() if oid.startswith("sha256:") else oid.lower()
    return checksum if re.fullmatch(r"[0-9a-f]{64}", checksum) else None

def estimate_model_suitability(filename: str, file_size: int | None, context_tokens: int = 4096,
                               system_ram_gib: float | None = None, vram_gib: float = 8.0) -> dict:
    """Conservative fit heuristic for RTX 2070 SUPER; never guarantees a model will fit."""
    name = str(filename or "").upper()
    match = re.search(r"(IQ[1-4](?:_[A-Z0-9]+)*|Q[2-8](?:_[A-Z0-9]+)*|BF16|F16|F32)", name)
    quant = match.group(1) if match else "unknown quantization"
    if system_ram_gib is None:
        try:
            # Prefer currently available memory on Linux; fall back to physical total elsewhere.
            available_kib = None
            try:
                for line in Path("/proc/meminfo").read_text(encoding="ascii").splitlines():
                    if line.startswith("MemAvailable:"):
                        available_kib = int(line.split()[1])
                        break
            except (OSError, ValueError, IndexError):
                pass
            system_ram_gib = (available_kib / (1024 ** 2)) if available_kib is not None else (
                os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / (1024 ** 3)
            )
        except (AttributeError, OSError, ValueError):
            system_ram_gib = None
    size_gib = file_size / (1024 ** 3) if isinstance(file_size, int) and file_size > 0 else None
    # Reserve ~1.5 GiB for CUDA/runtime and KV cache at 4K; larger contexts need more.
    kv_reserve = 1.0 + max(0, context_tokens - 4096) / 4096 * 0.5
    usable = max(0.0, vram_gib - 1.5 - kv_reserve)
    estimated_weights = size_gib * 1.05 if size_gib is not None else None
    if size_gib is None:
        level, warning = "unknown", "File size is unknown; inspect the model card and monitor VRAM before loading."
    elif estimated_weights <= usable:
        level, warning = "likely", "Likely to fit with full/near-full GPU offload, but architecture and KV cache can change the result."
    elif estimated_weights <= vram_gib + 4:
        level, warning = "partial", "May require partial GPU offload and substantial system RAM; performance may be lower."
    else:
        level, warning = "impractical", "Likely impractical for this 8 GB GPU at the selected context; choose a smaller model or quantization."
    if quant == "unknown quantization":
        warning += " Quantization could not be inferred reliably from the filename."
    if system_ram_gib is not None and size_gib is not None and system_ram_gib < size_gib * 1.25:
        warning += " Available system RAM appears low for CPU-offloaded weights."
    return {"level": level, "quantization": quant, "file_gib": round(size_gib, 2) if size_gib is not None else None,
            "context_tokens": context_tokens, "system_ram_gib": round(system_ram_gib, 1) if system_ram_gib is not None else None,
            "estimated_kv_reserve_gib": round(kv_reserve, 2),
            "estimated_usable_vram_gib": round(usable, 2), "warning": warning}


def _regular_file_size_at(directory_fd: int, name: str) -> int | None:
    """Return a regular entry's size relative to a pinned directory, or None if absent."""
    flags = (os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
             | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_CLOEXEC", 0))
    try:
        descriptor = os.open(name, flags, dir_fd=directory_fd)
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise ValueError("Expected a regular, non-symlink partial-download file.") from exc
    try:
        info = os.fstat(descriptor)
        if not stat.S_ISREG(info.st_mode):
            raise ValueError("Expected a regular, non-symlink partial-download file.")
        return info.st_size
    finally:
        os.close(descriptor)


def _open_regular_file_readonly_at(parent: Path, name: str):
    """Open a regular file relative to a no-follow pinned parent directory."""
    parent_fd = _open_absolute_directory_nofollow(parent)
    try:
        flags = (os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
                 | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_CLOEXEC", 0))
        try:
            descriptor = os.open(name, flags, dir_fd=parent_fd)
        except OSError as exc:
            raise ValueError("Expected a readable regular, non-symlink file.") from exc
    finally:
        os.close(parent_fd)
    try:
        if not stat.S_ISREG(os.fstat(descriptor).st_mode):
            raise ValueError("Expected a readable regular, non-symlink file.")
        handle = os.fdopen(descriptor, "rb")
        descriptor = -1
        return handle
    finally:
        if descriptor >= 0:
            os.close(descriptor)


def _open_regular_file_writable_at(parent: Path, name: str, *, append: bool):
    """Create/open a regular partial relative to a no-follow pinned parent."""
    parent_fd = _open_absolute_directory_nofollow(parent)
    try:
        flags = (os.O_WRONLY | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0)
                 | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_CLOEXEC", 0))
        if append:
            flags |= os.O_APPEND
        try:
            descriptor = os.open(name, flags, 0o600, dir_fd=parent_fd)
        except OSError as exc:
            raise ValueError("Expected a writable regular, non-symlink partial file.") from exc
    finally:
        os.close(parent_fd)
    try:
        if not stat.S_ISREG(os.fstat(descriptor).st_mode):
            raise ValueError("Expected a writable regular, non-symlink partial file.")
        if not append:
            os.ftruncate(descriptor, 0)
        handle = os.fdopen(descriptor, "ab" if append else "wb")
        descriptor = -1
        return handle
    finally:
        if descriptor >= 0:
            os.close(descriptor)


def _sha256_file_at(parent: Path, name: str) -> str:
    """Hash a regular file opened relative to its pinned parent directory."""
    digest = hashlib.sha256()
    with _open_regular_file_readonly_at(parent, name) as handle:
        for chunk in iter(lambda: handle.read(CHUNK_SIZE), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _open_regular_file_readonly(path: Path):
    """Open a regular file without following a leaf symlink or blocking on a FIFO."""
    flags = (os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
             | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_CLOEXEC", 0))
    try:
        descriptor = os.open(path, flags)
    except OSError as exc:
        raise ValueError("Expected a readable regular, non-symlink file.") from exc
    try:
        if not stat.S_ISREG(os.fstat(descriptor).st_mode):
            raise ValueError("Expected a readable regular, non-symlink file.")
        handle = os.fdopen(descriptor, "rb")
        descriptor = -1
        return handle
    finally:
        if descriptor >= 0:
            os.close(descriptor)


def _open_regular_file_writable(path: Path, *, append: bool):
    """Open/create a regular partial file without following links or blocking on special files."""
    flags = (os.O_WRONLY | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0)
             | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_CLOEXEC", 0))
    if append:
        flags |= os.O_APPEND
    try:
        descriptor = os.open(path, flags, 0o600)
    except OSError as exc:
        raise ValueError("Expected a writable regular, non-symlink partial file.") from exc
    try:
        if not stat.S_ISREG(os.fstat(descriptor).st_mode):
            raise ValueError("Expected a writable regular, non-symlink partial file.")
        if not append:
            os.ftruncate(descriptor, 0)
        handle = os.fdopen(descriptor, "ab" if append else "wb")
        descriptor = -1
        return handle
    finally:
        if descriptor >= 0:
            os.close(descriptor)


def _sha256_file(path: Path) -> str:
    """Hash a potentially multi-gigabyte GGUF incrementally without loading it into RAM."""
    digest = hashlib.sha256()
    with _open_regular_file_readonly(path) as handle:
        for chunk in iter(lambda: handle.read(CHUNK_SIZE), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _trusted_download_url(value: str) -> bool:
    """Accept only HTTPS URLs on Hugging Face's documented file/CDN host families."""
    try:
        parsed = urlparse(value)
        port = parsed.port
    except (TypeError, ValueError):
        return False
    host = (parsed.hostname or "").casefold()
    trusted_host = (
        host == "huggingface.co"
        or host.endswith(".xethub.hf.co")
        or host.endswith(".hf.co")
        or host.endswith(".huggingface.co")
    )
    return bool(
        parsed.scheme == "https" and trusted_host
        and not parsed.username and not parsed.password and not parsed.fragment
        and (port is None or port == 443)
    )


def _get_trusted_download_response(url: str, *, headers: dict[str, str],
                                   timeout: float, max_redirects: int = 5):
    """Follow only HTTPS redirects whose destination is validated before requesting it."""
    current = url
    for redirect_count in range(max_redirects + 1):
        if not _trusted_download_url(current):
            raise ValueError("Hugging Face download URL or redirect points to an untrusted host.")
        response = requests.get(
            current, stream=True, allow_redirects=False, timeout=timeout, headers=headers,
        )
        if response.status_code not in {301, 302, 303, 307, 308}:
            return response
        location = response.headers.get("Location", "")
        response.close()
        if not location:
            raise ValueError("Hugging Face returned a redirect without a Location header.")
        if redirect_count >= max_redirects:
            raise ValueError("Hugging Face exceeded the allowed number of download redirects.")
        current = urljoin(current, location)
        if not _trusted_download_url(current):
            raise ValueError("Hugging Face redirected the download to an untrusted host.")
    raise ValueError("Hugging Face exceeded the allowed number of download redirects.")


def _partial_download_path(target: Path, repo_id: str, repo_path: str, revision: str) -> Path:
    """Return a stable partial path bound to one immutable Hugging Face file."""
    identity = hashlib.sha256(
        (repo_id + chr(0) + repo_path + chr(0) + revision).encode("utf-8")
    ).hexdigest()[:24]
    return target.parent / ("." + target.name + "." + identity + ".part")


def _open_or_create_directory_chain(base: Path, components: list[str]) -> int:
    """Create and pin nested directories without following any component symlink."""
    descriptor = _open_absolute_directory_nofollow(base)
    flags = (os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
             | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0))
    try:
        for component in components:
            try:
                os.mkdir(component, mode=0o777, dir_fd=descriptor)
            except FileExistsError:
                pass
            child = os.open(component, flags, dir_fd=descriptor)
            os.close(descriptor)
            descriptor = child
        return descriptor
    except Exception:
        os.close(descriptor)
        raise


def _open_absolute_directory_nofollow(path: Path) -> int:
    """Pin an absolute directory path while rejecting symlinks in every component."""
    absolute = Path(os.path.abspath(path))
    flags = (os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
             | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0))
    descriptor = os.open(absolute.anchor, flags)
    try:
        for component in absolute.parts[1:]:
            child = os.open(component, flags, dir_fd=descriptor)
            os.close(descriptor)
            descriptor = child
        return descriptor
    except Exception:
        os.close(descriptor)
        raise


def _entry_exists_at(directory_fd: int, name: str) -> bool:
    """Check a directory entry without following a leaf symlink."""
    try:
        os.stat(name, dir_fd=directory_fd, follow_symlinks=False)
        return True
    except FileNotFoundError:
        return False


def _unlink_at(directory_fd: int, name: str) -> None:
    """Remove a leaf relative to the transaction's pinned parent descriptor."""
    try:
        os.unlink(name, dir_fd=directory_fd)
    except FileNotFoundError:
        pass


def _open_regular_file_readonly_fd(directory_fd: int, name: str):
    flags = (os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
             | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_CLOEXEC", 0))
    try:
        descriptor = os.open(name, flags, dir_fd=directory_fd)
    except OSError as exc:
        raise ValueError("Expected a readable regular, non-symlink file.") from exc
    try:
        if not stat.S_ISREG(os.fstat(descriptor).st_mode):
            raise ValueError("Expected a readable regular, non-symlink file.")
        handle = os.fdopen(descriptor, "rb")
        descriptor = -1
        return handle
    finally:
        if descriptor >= 0:
            os.close(descriptor)


def _open_regular_file_writable_fd(directory_fd: int, name: str, *, append: bool):
    flags = (os.O_WRONLY | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0)
             | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_CLOEXEC", 0))
    if append:
        flags |= os.O_APPEND
    try:
        descriptor = os.open(name, flags, 0o600, dir_fd=directory_fd)
    except OSError as exc:
        raise ValueError("Expected a writable regular, non-symlink partial file.") from exc
    try:
        if not stat.S_ISREG(os.fstat(descriptor).st_mode):
            raise ValueError("Expected a writable regular, non-symlink partial file.")
        if not append:
            os.ftruncate(descriptor, 0)
        handle = os.fdopen(descriptor, "ab" if append else "wb")
        descriptor = -1
        return handle
    finally:
        if descriptor >= 0:
            os.close(descriptor)


def _sha256_file_fd(directory_fd: int, name: str) -> str:
    digest = hashlib.sha256()
    with _open_regular_file_readonly_fd(directory_fd, name) as handle:
        for chunk in iter(lambda: handle.read(CHUNK_SIZE), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _promote_partial_without_overwrite_at(directory_fd: int, partial_name: str,
                                           target_name: str) -> None:
    """Publish only the verified regular-file inode within the pinned directory."""
    with _open_regular_file_readonly_fd(directory_fd, partial_name) as source:
        source_info = os.fstat(source.fileno())
        os.link(partial_name, target_name, src_dir_fd=directory_fd,
                dst_dir_fd=directory_fd, follow_symlinks=False)
        try:
            published_info = os.stat(
                target_name, dir_fd=directory_fd, follow_symlinks=False,
            )
            if (not stat.S_ISREG(published_info.st_mode)
                    or (published_info.st_dev, published_info.st_ino)
                    != (source_info.st_dev, source_info.st_ino)):
                # The leaf changed between opening it and linkat. Do not leave
                # a symlink or unrelated inode published as the model.
                os.unlink(target_name, dir_fd=directory_fd)
                raise ValueError("Partial file changed during atomic publication.")
            current_partial = os.stat(
                partial_name, dir_fd=directory_fd, follow_symlinks=False,
            )
            if (current_partial.st_dev, current_partial.st_ino) == (
                    source_info.st_dev, source_info.st_ino):
                os.unlink(partial_name, dir_fd=directory_fd)
        except Exception:
            raise


def _promote_partial_without_overwrite(partial: Path, target: Path) -> None:
    """Publish a verified partial using one pinned parent directory descriptor."""
    # Both leaves share a parent. Pin that directory before publication so a
    # concurrent rename/replacement of its pathname cannot redirect either
    # the hard-link or cleanup operation into a different directory.
    if partial.parent != target.parent:
        raise ValueError("Partial download and model target must share a parent directory.")
    directory_fd = _open_absolute_directory_nofollow(partial.parent)
    try:
        # A same-directory hard link is atomic and fails if the target exists;
        # never fall back to replace(), which could overwrite a user's model.
        os.link(
            partial.name, target.name, src_dir_fd=directory_fd,
            dst_dir_fd=directory_fd, follow_symlinks=False,
        )
        os.unlink(partial.name, dir_fd=directory_fd)
    finally:
        os.close(directory_fd)


def download_gguf(repo_id: str, filename: str, destination_dir: str | Path,
                  progress: Callable[[int, int | None], None] | None = None,
                  timeout: float = 30, cancel_event: threading.Event | None = None,
                  expected_size: int | None = None, expected_sha256: str | None = None,
                  revision: str | None = None, resume: bool = True,
                  _transaction_parent_fd: int | None = None) -> Path:
    repo_id = validate_repo_id(repo_id)
    repo_path = validate_repo_path(filename)
    if (expected_size is not None and (not isinstance(expected_size, int)
            or isinstance(expected_size, bool) or expected_size < 0)):
        raise ValueError("Expected model size must be a non-negative integer.")
    if (not isinstance(timeout, (int, float)) or isinstance(timeout, bool)
            or not math.isfinite(timeout) or timeout <= 0):
        raise ValueError("Download timeout must be a finite positive number.")
    requested_destination = Path(destination_dir).expanduser()
    if _transaction_parent_fd is None:
        destination = requested_destination.resolve()
        destination.mkdir(parents=True, exist_ok=True)
    else:
        # A retry must reuse the already-pinned directory, not resolve or
        # recreate a pathname that may have changed since the first attempt.
        destination = Path(os.path.abspath(requested_destination))
    path_parts = repo_path.split("/")
    target_parent = destination.joinpath(*path_parts[:-1])
    target = target_parent / path_parts[-1]
    if expected_sha256 and not re.fullmatch(r"[0-9a-fA-F]{64}", expected_sha256):
        raise ValueError("Expected SHA-256 checksum is malformed.")
    revision = revision or get_model_details(repo_id)["sha"]
    if not isinstance(revision, str) or not re.fullmatch(r"[0-9a-fA-F]{40}", revision):
        raise ValueError("A full 40-character immutable Hugging Face commit SHA is required.")
    url = f"https://{HF_HOST}/{quote(repo_id, safe='/')}/resolve/{quote(revision, safe='')}/{quote(repo_path, safe='/')}"
    # Bind retained bytes to this exact repository, path and immutable revision.
    partial = _partial_download_path(target, repo_id, repo_path, revision)
    # Create nested repository directories relative to pinned descriptors.
    # Reject symlinks in every repository-path component rather than resolving
    # them and potentially downloading outside the selected destination.
    transaction_parent_fd = (
        os.dup(_transaction_parent_fd)
        if _transaction_parent_fd is not None
        else _open_or_create_directory_chain(destination, path_parts[:-1])
    )
    try:
        try:
            os.stat(target.name, dir_fd=transaction_parent_fd, follow_symlinks=False)
        except FileNotFoundError:
            pass
        else:
            raise FileExistsError(f"Model already exists: {target}")
        partial_size = _regular_file_size_at(transaction_parent_fd, partial.name)
        offset = partial_size if resume and partial_size is not None else 0
        if expected_size is not None and offset > expected_size:
            _unlink_at(transaction_parent_fd, partial.name)
            offset = 0
        # Reject known-size downloads before opening a network connection when the
        # destination volume cannot hold the remaining bytes. This is especially
        # important for multi-gigabyte GGUF files and resumable partial downloads.
        if expected_size is not None:
            available = shutil.disk_usage(destination).free
            required = max(0, expected_size - offset)
            if required > available:
                raise ValueError(
                    f"Insufficient free disk space for the remaining {required:,} bytes."
                )
        # GGUF downloads and byte-range resumes must operate on the exact stored
        # bytes. Requests otherwise advertises compression encodings and may
        # transparently decode a response, making Content-Length/Content-Range
        # disagree with the bytes written and the catalogue's LFS size.
        headers = {"Accept-Encoding": "identity"}
        if offset:
            headers["Range"] = f"bytes={offset}-"
        response = _get_trusted_download_response(
            url, headers=headers, timeout=timeout,
        )
        if offset and response.status_code == 416:
            content_range = response.headers.get("Content-Range", "")
            match = re.fullmatch(r"bytes \*/(\d+)", content_range)
            response.close()
            if match and offset == int(match.group(1)) and (expected_size is None or offset == expected_size):
                digest = _sha256_file_fd(transaction_parent_fd, partial.name)
                with _open_regular_file_readonly_fd(transaction_parent_fd, partial.name) as check:
                    if check.read(4) != b"GGUF":
                        _unlink_at(transaction_parent_fd, partial.name)
                        raise ValueError("Retained partial file does not have the GGUF signature.")
                if expected_sha256 and digest.lower() != expected_sha256.lower():
                    _unlink_at(transaction_parent_fd, partial.name)
                    raise ValueError("Retained partial file SHA-256 does not match Hugging Face's published checksum.")
                if progress:
                    progress(offset, expected_size if expected_size is not None else offset)
                if _entry_exists_at(transaction_parent_fd, target.name):
                    raise FileExistsError(f"Model appeared during download: {target}")
                _promote_partial_without_overwrite_at(transaction_parent_fd, partial.name, target.name)
                return target
            _unlink_at(transaction_parent_fd, partial.name)
            return download_gguf(repo_id, repo_path, destination, progress, timeout, cancel_event,
                                 expected_size, expected_sha256, revision, resume=False,
                                 _transaction_parent_fd=transaction_parent_fd)
        try:
            response.raise_for_status()
        except Exception:
            response.close()
            raise
        if offset and response.status_code != 206:
            response.close()
            _unlink_at(transaction_parent_fd, partial.name)
            return download_gguf(repo_id, repo_path, destination, progress, timeout, cancel_event,
                                 expected_size, expected_sha256, revision, resume=False,
                                 _transaction_parent_fd=transaction_parent_fd)
        if not offset and response.status_code == 206:
            response.close()
            raise IOError("Server returned a partial response without a resume request.")
        raw_length = response.headers.get("Content-Length")
        if raw_length is not None and not re.fullmatch(r"[0-9]+", str(raw_length)):
            response.close()
            if offset:
                _unlink_at(transaction_parent_fd, partial.name)
            raise IOError("Server returned an invalid Content-Length header.")
        remaining = int(raw_length) if raw_length is not None else None
        if not offset and expected_size is not None and remaining is not None and remaining != expected_size:
            response.close()
            raise IOError(
                f"Server Content-Length ({remaining:,}) does not match the expected model size ({expected_size:,} bytes)."
            )
        if offset:
            content_range = response.headers.get("Content-Range", "")
            match = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)", content_range)
            if not match:
                response.close()
                _unlink_at(transaction_parent_fd, partial.name)
                raise IOError("Server returned an invalid range response; partial download was reset.")
            range_start, range_end, range_total = map(int, match.groups())
            range_length = range_end - range_start + 1
            if (range_start != offset or range_end < range_start or range_total <= range_end
                    or (remaining is not None and remaining != range_length)
                    or (expected_size is not None and range_total != expected_size)):
                response.close()
                _unlink_at(transaction_parent_fd, partial.name)
                raise IOError("Server returned inconsistent range metadata; partial download was reset.")
            total = range_total
        else:
            total = remaining if remaining is not None else expected_size
        # Close the acquired response if preparation fails before streaming.
        # Disk-usage inspection and retained-prefix hashing can both raise here.
        try:
            free = shutil.disk_usage(destination).free
            if total is not None and max(0, total - offset) > free:
                raise OSError(f"Not enough free disk space for the remaining {total - offset:,} bytes.")
            received = offset
            digest = hashlib.sha256()
            if offset:
                with _open_regular_file_readonly_fd(transaction_parent_fd, partial.name) as existing:
                    for chunk in iter(lambda: existing.read(CHUNK_SIZE), b""):
                        digest.update(chunk)
        except Exception:
            response.close()
            raise
        try:
            with _open_regular_file_writable_fd(transaction_parent_fd, partial.name, append=bool(offset)) as handle:
                for chunk in response.iter_content(chunk_size=CHUNK_SIZE):
                    if not chunk:
                        continue
                    if cancel_event is not None and cancel_event.is_set():
                        handle.flush()
                        os.fsync(handle.fileno())
                        raise DownloadCancelled(f"Download cancelled safely; {received:,} bytes retained for resume.")
                    next_received = received + len(chunk)
                    if total is not None and next_received > total:
                        # Do not let a server that lies about Content-Length or range
                        # metadata fill the model volume beyond the advertised size.
                        raise IOError(
                            f"Download exceeded the advertised size of {total:,} bytes."
                        )
                    if next_received - offset > free:
                        raise OSError("Download stopped because available disk space was exhausted.")
                    received = next_received
                    handle.write(chunk)
                    digest.update(chunk)
                    if progress:
                        progress(received, total)
                handle.flush()
                os.fsync(handle.fileno())
            if cancel_event is not None and cancel_event.is_set():
                raise DownloadCancelled(f"Download cancelled safely; {received:,} bytes retained for resume.")
            if total is not None and received != total:
                raise IOError(f"Incomplete download: received {received:,} of {total:,} bytes; partial retained for resume.")
            if expected_size is not None and received != expected_size:
                raise IOError(f"File size mismatch: received {received:,} of {expected_size:,} bytes.")
            with _open_regular_file_readonly_fd(transaction_parent_fd, partial.name) as verification:
                if verification.read(4) != b"GGUF":
                    raise ValueError("Downloaded file does not have the GGUF file signature.")
            if expected_sha256 and digest.hexdigest().lower() != expected_sha256.lower():
                raise ValueError("Downloaded file SHA-256 does not match Hugging Face's published checksum.")
            if _entry_exists_at(transaction_parent_fd, target.name):
                raise FileExistsError(f"Model appeared during download: {target}")
            _promote_partial_without_overwrite_at(transaction_parent_fd, partial.name, target.name)
            return target
        except DownloadCancelled:
            raise
        except Exception as exc:
            if ((isinstance(exc, ValueError) and "SHA-256" in str(exc))
                    or (isinstance(exc, OSError) and "exceeded the advertised size" in str(exc))):
                _unlink_at(transaction_parent_fd, partial.name)
            # Keep a valid prefix only when the server can resume. Re-open through
            # the same no-follow/nonblocking descriptor path: cleanup must not hang
            # if the partial was replaced with a FIFO while handling another error.
            else:
                try:
                    with _open_regular_file_readonly_fd(transaction_parent_fd, partial.name) as check:
                        info = os.fstat(check.fileno())
                        if info.st_size < 4 or check.read(4) != b"GGUF":
                            _unlink_at(transaction_parent_fd, partial.name)
                except (OSError, ValueError):
                    # Unlink removes the directory entry itself; it never follows
                    # a leaf symlink. A special-file replacement is not resumable.
                    _unlink_at(transaction_parent_fd, partial.name)
            raise
        finally:
            response.close()


    finally:
        os.close(transaction_parent_fd)


_PARTIAL_DOWNLOAD_NAME = re.compile(r"^\..+\.gguf\.[0-9a-f]{24}\.part$", re.IGNORECASE)


def list_stale_partial_downloads(models_dir: str | Path, *,
                                 older_than_seconds: int = 7 * 24 * 60 * 60,
                                 now: float | None = None) -> list[dict]:
    """List old, recognisable resumable GGUF partials without following symlinks."""
    root = Path(models_dir)
    if root.is_symlink():
        raise ValueError("Model directory must not be a symbolic link.")
    root = root.resolve(strict=True)
    if not root.is_dir():
        raise ValueError("Model directory is not a directory.")
    if (not isinstance(older_than_seconds, int) or isinstance(older_than_seconds, bool)
            or older_than_seconds < 60):
        raise ValueError("Partial retention age must be at least 60 seconds.")
    current_time = time.time() if now is None else float(now)
    cutoff = current_time - older_than_seconds
    results = []
    for candidate in root.rglob(".*.part"):
        try:
            if candidate.is_symlink() or not candidate.is_file():
                continue
            relative = candidate.relative_to(root)
            if any(part.is_symlink() for part in candidate.parents if part != root):
                continue
            if not _PARTIAL_DOWNLOAD_NAME.fullmatch(candidate.name):
                continue
            info = candidate.stat(follow_symlinks=False)
            if info.st_mtime > cutoff or info.st_size < 4:
                continue
            # Pin the inspected inode: a path replacement between stat() and
            # open() must not redirect this read to a FIFO or symlink.
            flags = (os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
                     | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_CLOEXEC", 0))
            descriptor = os.open(candidate, flags)
            try:
                opened = os.fstat(descriptor)
                if not stat.S_ISREG(opened.st_mode) or opened.st_size < 4:
                    continue
                if os.read(descriptor, 4) != b"GGUF":
                    continue
                info = opened
            finally:
                os.close(descriptor)
            results.append({
                "path": relative.as_posix(), "size_bytes": info.st_size,
                "modified_at": int(info.st_mtime),
                "age_seconds": max(0, int(current_time - info.st_mtime)),
            })
        except (OSError, ValueError):
            continue
    return sorted(results, key=lambda item: (item["modified_at"], item["path"]))


def _open_model_parent(root: Path, parts: tuple[str, ...]) -> int:
    """Open a relative parent directory chain without following symlinks."""
    flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0)
    descriptor = os.open(root, flags)
    try:
        for part in parts:
            child = os.open(part, flags, dir_fd=descriptor)
            os.close(descriptor)
            descriptor = child
        return descriptor
    except Exception:
        os.close(descriptor)
        raise


def _remove_pinned_gguf(root: Path, relative: PurePosixPath, *, stale_before: float | None = None) -> int:
    """Validate and unlink a GGUF entry relative to its pinned parent directory."""
    parent_fd = _open_model_parent(root, relative.parts[:-1])
    file_fd = -1
    try:
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_CLOEXEC", 0)
        try:
            file_fd = os.open(relative.name, flags, dir_fd=parent_fd)
        except OSError as exc:
            raise ValueError("Model path is not a regular, non-symlink file.") from exc
        info = os.fstat(file_fd)
        if not stat.S_ISREG(info.st_mode):
            raise ValueError("Model path is not a regular, non-symlink file.")
        if info.st_size < 4:
            raise ValueError("GGUF file is too small to be valid.")
        if stale_before is not None and info.st_mtime > stale_before:
            raise PermissionError("Partial download is not old enough for cleanup.")
        if os.read(file_fd, 4) != b"GGUF":
            raise ValueError("File does not have a valid GGUF signature.")
        # Refuse to unlink if the directory entry changed while its descriptor
        # was being inspected. The parent descriptor remains pinned throughout.
        current = os.stat(relative.name, dir_fd=parent_fd, follow_symlinks=False)
        if (not stat.S_ISREG(current.st_mode)
                or (current.st_dev, current.st_ino) != (info.st_dev, info.st_ino)):
            raise ValueError("File changed during removal; no file was deleted.")
        os.unlink(relative.name, dir_fd=parent_fd)
        return info.st_size
    finally:
        if file_fd >= 0:
            os.close(file_fd)
        os.close(parent_fd)


def remove_stale_partial_download(models_dir: str | Path, relative_path: str, *,
                                  confirmation: str,
                                  older_than_seconds: int = 7 * 24 * 60 * 60,
                                  now: float | None = None) -> dict:
    """Delete one explicitly confirmed stale GGUF partial; never touch model files."""
    if not isinstance(relative_path, str) or not relative_path or "\\\\" in relative_path:
        raise ValueError("Partial-download path is invalid.")
    root = Path(models_dir)
    if root.is_symlink():
        raise ValueError("Model directory must not be a symbolic link.")
    root = root.resolve(strict=True)
    relative = PurePosixPath(relative_path)
    if (relative.is_absolute() or not relative.parts or ".." in relative.parts
            or not _PARTIAL_DOWNLOAD_NAME.fullmatch(relative.name)):
        raise ValueError("Partial-download path is invalid.")
    normalized = relative.as_posix()
    if confirmation != f"DELETE PARTIAL {normalized}":
        raise PermissionError("Type the exact DELETE PARTIAL <path> confirmation.")
    if (not isinstance(older_than_seconds, int) or isinstance(older_than_seconds, bool)
            or older_than_seconds < 60):
        raise ValueError("Partial-download retention period is invalid.")
    current_time = time.time() if now is None else float(now)
    size = _remove_pinned_gguf(root, relative, stale_before=current_time - older_than_seconds)
    return {"path": normalized, "size_bytes": size, "removed": True}


def remove_downloaded_model(models_dir: str | Path, relative_path: str, *,
                            active_model: str = "", confirmation: str) -> dict:
    """Remove one inactive GGUF file only; never remove directories or active models."""
    root = Path(models_dir)
    if root.is_symlink():
        raise ValueError("Model directory must not be a symbolic link.")
    root = root.resolve(strict=True)
    if not isinstance(relative_path, str) or not relative_path or "\\\\" in relative_path:
        raise ValueError("Model path is invalid.")
    relative = PurePosixPath(relative_path)
    if (relative.is_absolute() or not relative.parts or ".." in relative.parts
            or relative.suffix.casefold() != ".gguf"):
        raise ValueError("Only a relative GGUF file path can be removed.")
    normalized = relative.as_posix()
    if active_model and (normalized == active_model or relative.name == active_model):
        raise PermissionError("The currently selected model is protected and cannot be removed.")
    if confirmation != f"DELETE MODEL {normalized}":
        raise PermissionError("Type the exact DELETE MODEL <path> confirmation.")
    size = _remove_pinned_gguf(root, relative)
    return {"path": normalized, "size_bytes": size, "removed": True}


_GGUF_VALUE_FORMATS = {
    0: ("<B", 1), 1: ("<b", 1), 2: ("<H", 2), 3: ("<h", 2),
    4: ("<I", 4), 5: ("<i", 4), 6: ("<f", 4), 7: ("<?", 1),
    10: ("<Q", 8), 11: ("<q", 8), 12: ("<d", 8),
}


def inspect_gguf_file(path: str | Path) -> dict:
    """Read bounded GGUF header metadata without loading tensor data into memory."""
    candidate = Path(path)
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_CLOEXEC", 0)
    try:
        descriptor = os.open(candidate, flags)
    except OSError as exc:
        raise ValueError("Model must be a readable regular, non-symlink GGUF file.") from exc
    try:
        info = os.fstat(descriptor)
        if not stat.S_ISREG(info.st_mode):
            raise ValueError("Model must be a regular, non-symlink GGUF file.")
        size = info.st_size
        if size < 24:
            raise ValueError("GGUF file is too small to contain a valid header.")
        handle_context = os.fdopen(descriptor, "rb")
        descriptor = -1
    finally:
        if descriptor >= 0:
            os.close(descriptor)

    def read_exact(handle, length: int) -> bytes:
        if length < 0 or length > 1024 * 1024:
            raise ValueError("GGUF metadata field exceeds the safe inspection limit.")
        value = handle.read(length)
        if len(value) != length:
            raise ValueError("GGUF metadata is truncated.")
        return value

    def read_u32(handle) -> int:
        return struct.unpack("<I", read_exact(handle, 4))[0]

    def read_u64(handle) -> int:
        return struct.unpack("<Q", read_exact(handle, 8))[0]

    def skip_exact(handle, length: int) -> None:
        # Metadata is capped by its on-disk header position as well as file size.
        # Seeking lets large fixed-width arrays be skipped without allocating or
        # iterating over every tokenizer entry.
        end = handle.tell() + length
        if length < 0 or end > size or end > 16 * 1024 * 1024:
            raise ValueError("GGUF metadata header exceeds the 16 MiB inspection limit.")
        handle.seek(end)

    def read_string(handle, keep: bool = True):
        length = read_u64(handle)
        if length > 1024 * 1024:
            raise ValueError("GGUF metadata string is too large.")
        if not keep:
            skip_exact(handle, length)
            return None
        return read_exact(handle, length).decode("utf-8", errors="strict")

    def read_value(handle, value_type: int, keep: bool = True):
        if value_type == 8:
            return read_string(handle, keep)
        if value_type == 9:
            subtype = read_u32(handle)
            count = read_u64(handle)
            if subtype == 9:
                raise ValueError("Nested GGUF metadata arrays are unsupported.")
            if subtype == 8:
                # A string needs at least its 8-byte length prefix. The header
                # byte limit therefore provides a tight bound on iteration too.
                if count > (16 * 1024 * 1024) // 8:
                    raise ValueError("GGUF metadata array exceeds the safe inspection limit.")
                values = []
                for index in range(count):
                    value = read_string(handle, keep and index < 64)
                    if keep and index < 64:
                        values.append(value)
                return values if keep else None
            if subtype not in _GGUF_VALUE_FORMATS:
                raise ValueError("GGUF metadata uses an unsupported array value type.")
            fmt, item_length = _GGUF_VALUE_FORMATS[subtype]
            retained = min(count, 64) if keep else 0
            values = []
            for _ in range(retained):
                values.append(struct.unpack(fmt, read_exact(handle, item_length))[0])
            skip_exact(handle, (count - retained) * item_length)
            return values if keep else None
        if value_type not in _GGUF_VALUE_FORMATS:
            raise ValueError("GGUF metadata uses an unsupported value type.")
        fmt, length = _GGUF_VALUE_FORMATS[value_type]
        raw = read_exact(handle, length)
        return struct.unpack(fmt, raw)[0] if keep else None

    relevant = {"general.architecture", "general.name", "general.file_type", "general.quantization_version"}
    values = {}
    with handle_context as handle:
        if read_exact(handle, 4) != b"GGUF":
            raise ValueError("File does not have a GGUF signature.")
        version = read_u32(handle)
        if version not in {2, 3}:
            raise ValueError("Only GGUF version 2 or 3 headers are supported.")
        tensor_count = read_u64(handle)
        metadata_count = read_u64(handle)
        if metadata_count > 100000 or tensor_count > 10_000_000:
            raise ValueError("GGUF header counts exceed the safe inspection limits.")
        for _ in range(metadata_count):
            key = read_string(handle)
            value_type = read_u32(handle)
            keep = key in relevant or key.endswith(".context_length") or key.endswith(".block_count")
            value = read_value(handle, value_type, keep)
            if handle.tell() > 16 * 1024 * 1024:
                raise ValueError("GGUF metadata header exceeds the 16 MiB inspection limit.")
            if keep:
                values[key] = value

    architecture = values.get("general.architecture")
    context_limit = values.get(f"{architecture}.context_length") if isinstance(architecture, str) else None
    block_count = values.get(f"{architecture}.block_count") if isinstance(architecture, str) else None
    quant_match = re.search(r"(?:^|[-_])(Q[0-9]+(?:_[A-Z0-9]+)*)(?:[-_.]|$)", candidate.name.upper())
    return {
        "filename": candidate.name,
        "size_bytes": size,
        "gguf_version": version,
        "tensor_count": tensor_count,
        "name": values.get("general.name") or candidate.stem,
        "architecture": architecture,
        "quantization": quant_match.group(1) if quant_match else None,
        "file_type": values.get("general.file_type"),
        "quantization_version": values.get("general.quantization_version"),
        "context_length": context_limit if isinstance(context_limit, int) else None,
        "block_count": block_count if isinstance(block_count, int) else None,
    }
    """Publish a verified partial using one pinned parent directory descriptor."""
    # Both leaves share a parent. Pin that directory before publication so a
    # concurrent rename/replacement of its pathname cannot redirect either
    # the hard-link or cleanup operation into a different directory.
    if partial.parent != target.parent:
        raise ValueError("Partial download and model target must share a parent directory.")
    flags = (os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
             | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0))
    directory_fd = os.open(partial.parent, flags)
    try:
        # A same-directory hard link is atomic and fails if the target exists;
        # never fall back to replace(), which could overwrite a user's model.
        os.link(
            partial.name, target.name, src_dir_fd=directory_fd,
            dst_dir_fd=directory_fd, follow_symlinks=False,
        )
        os.unlink(partial.name, dir_fd=directory_fd)
    finally:
        os.close(directory_fd)


def download_gguf(repo_id: str, filename: str, destination_dir: str | Path,
                  progress: Callable[[int, int | None], None] | None = None,
                  timeout: float = 30, cancel_event: threading.Event | None = None,
                  expected_size: int | None = None, expected_sha256: str | None = None,
                  revision: str | None = None, resume: bool = True) -> Path:
    repo_id = validate_repo_id(repo_id)
    repo_path = validate_repo_path(filename)
    if expected_size is not None and (
        type(expected_size) is not int or expected_size < 0
    ):
        raise ValueError("Expected size must be a non-negative integer.")
    if (isinstance(timeout, bool) or not isinstance(timeout, (int, float))
            or timeout <= 0 or (isinstance(timeout, float) and not math.isfinite(timeout))):
        raise ValueError("Download timeout must be a finite positive number.")
    destination = Path(destination_dir).expanduser().resolve()
    destination.mkdir(parents=True, exist_ok=True)
    path_parts = repo_path.split("/")
    target_parent = destination.joinpath(*path_parts[:-1])
    target_parent.mkdir(parents=True, exist_ok=True)
    target_parent = target_parent.resolve()
    if not target_parent.is_relative_to(destination):
        raise ValueError("Nested repository path resolves outside the chosen download folder.")
    target = target_parent / path_parts[-1]
    if target.exists():
        raise FileExistsError(f"Model already exists: {target}")
    if expected_sha256 and not re.fullmatch(r"[0-9a-fA-F]{64}", expected_sha256):
        raise ValueError("Expected SHA-256 checksum is malformed.")
    revision = revision or get_model_details(repo_id)["sha"]
    if not isinstance(revision, str) or not re.fullmatch(r"[0-9a-fA-F]{40}", revision):
        raise ValueError("A full 40-character immutable Hugging Face commit SHA is required.")
    url = f"https://{HF_HOST}/{quote(repo_id, safe='/')}/resolve/{quote(revision, safe='')}/{quote(repo_path, safe='/')}"
    # Bind retained bytes to this exact repository, path and immutable revision.
    partial = _partial_download_path(target, repo_id, repo_path, revision)
    if partial.is_symlink():
        raise ValueError("Refusing to follow a symbolic link at the partial-download path.")
    offset = partial.stat().st_size if resume and partial.exists() else 0
    if expected_size is not None and offset > expected_size:
        partial.unlink(missing_ok=True)
        offset = 0
    # Reject known-size downloads before opening a network connection when the
    # destination volume cannot hold the remaining bytes. This is especially
    # important for multi-gigabyte GGUF files and resumable partial downloads.
    if expected_size is not None:
        available = shutil.disk_usage(destination).free
        required = max(0, expected_size - offset)
        if required > available:
            raise ValueError(
                f"Insufficient free disk space for the remaining {required:,} bytes."
            )
    # GGUF downloads and byte-range resumes must operate on the exact stored
    # bytes. Requests otherwise advertises compression encodings and may
    # transparently decode a response, making Content-Length/Content-Range
    # disagree with the bytes written and the catalogue's LFS size.
    headers = {"Accept-Encoding": "identity"}
    if offset:
        headers["Range"] = f"bytes={offset}-"
    response = _get_trusted_download_response(
        url, headers=headers, timeout=timeout,
    )
    if offset and response.status_code == 416:
        content_range = response.headers.get("Content-Range", "")
        match = re.fullmatch(r"bytes \*/(\d+)", content_range)
        response.close()
        if match and offset == int(match.group(1)) and (expected_size is None or offset == expected_size):
            digest = _sha256_file(partial)
            with _open_regular_file_readonly(partial) as check:
                if check.read(4) != b"GGUF":
                    partial.unlink(missing_ok=True)
                    raise ValueError("Retained partial file does not have the GGUF signature.")
            if expected_sha256 and digest.lower() != expected_sha256.lower():
                partial.unlink(missing_ok=True)
                raise ValueError("Retained partial file SHA-256 does not match Hugging Face's published checksum.")
            if progress:
                progress(offset, expected_size if expected_size is not None else offset)
            if target.exists():
                raise FileExistsError(f"Model appeared during download: {target}")
            _promote_partial_without_overwrite(partial, target)
            return target
        partial.unlink(missing_ok=True)
        return download_gguf(repo_id, repo_path, destination, progress, timeout, cancel_event,
                             expected_size, expected_sha256, revision, resume=False)
    try:
        response.raise_for_status()
    except Exception:
        response.close()
        raise
    if offset and response.status_code != 206:
        response.close()
        partial.unlink(missing_ok=True)
        return download_gguf(repo_id, repo_path, destination, progress, timeout, cancel_event,
                             expected_size, expected_sha256, revision, resume=False)
    if not offset and response.status_code == 206:
        response.close()
        raise IOError("Server returned a partial response without a resume request.")
    raw_length = response.headers.get("Content-Length")
    if raw_length is not None and not re.fullmatch(r"[0-9]+", str(raw_length)):
        response.close()
        if offset:
            partial.unlink(missing_ok=True)
        raise IOError("Server returned an invalid Content-Length header.")
    remaining = int(raw_length) if raw_length is not None else None
    if not offset and expected_size is not None and remaining is not None and remaining != expected_size:
        response.close()
        raise IOError(
            f"Server Content-Length ({remaining:,}) does not match the expected model size ({expected_size:,} bytes)."
        )
    if offset:
        content_range = response.headers.get("Content-Range", "")
        match = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)", content_range)
        if not match:
            response.close()
            partial.unlink(missing_ok=True)
            raise IOError("Server returned an invalid range response; partial download was reset.")
        range_start, range_end, range_total = map(int, match.groups())
        range_length = range_end - range_start + 1
        if (range_start != offset or range_end < range_start or range_total <= range_end
                or (remaining is not None and remaining != range_length)
                or (expected_size is not None and range_total != expected_size)):
            response.close()
            partial.unlink(missing_ok=True)
            raise IOError("Server returned inconsistent range metadata; partial download was reset.")
        total = range_total
    else:
        total = remaining if remaining is not None else expected_size
    try:
        free = shutil.disk_usage(destination).free
        if total is not None and max(0, total - offset) > free:
            raise OSError(f"Not enough free disk space for the remaining {total - offset:,} bytes.")
        received = offset
        digest = hashlib.sha256()
        if offset:
            with _open_regular_file_readonly(partial) as existing:
                for chunk in iter(lambda: existing.read(CHUNK_SIZE), b""):
                    digest.update(chunk)
    except BaseException:
        response.close()
        raise
    try:
        with _open_regular_file_writable(partial, append=bool(offset)) as handle:
            for chunk in response.iter_content(chunk_size=CHUNK_SIZE):
                if not chunk:
                    continue
                if cancel_event is not None and cancel_event.is_set():
                    handle.flush()
                    os.fsync(handle.fileno())
                    raise DownloadCancelled(f"Download cancelled safely; {received:,} bytes retained for resume.")
                next_received = received + len(chunk)
                if total is not None and next_received > total:
                    # Do not let a server that lies about Content-Length or range
                    # metadata fill the model volume beyond the advertised size.
                    raise IOError(
                        f"Download exceeded the advertised size of {total:,} bytes."
                    )
                if next_received - offset > free:
                    raise OSError("Download stopped because available disk space was exhausted.")
                received = next_received
                handle.write(chunk)
                digest.update(chunk)
                if progress:
                    progress(received, total)
            handle.flush()
            os.fsync(handle.fileno())
        if cancel_event is not None and cancel_event.is_set():
            raise DownloadCancelled(f"Download cancelled safely; {received:,} bytes retained for resume.")
        if total is not None and received != total:
            raise IOError(f"Incomplete download: received {received:,} of {total:,} bytes; partial retained for resume.")
        if expected_size is not None and received != expected_size:
            raise IOError(f"File size mismatch: received {received:,} of {expected_size:,} bytes.")
        with _open_regular_file_readonly(partial) as verification:
            if verification.read(4) != b"GGUF":
                raise ValueError("Downloaded file does not have the GGUF file signature.")
        if expected_sha256 and digest.hexdigest().lower() != expected_sha256.lower():
            raise ValueError("Downloaded file SHA-256 does not match Hugging Face's published checksum.")
        if target.exists():
            raise FileExistsError(f"Model appeared during download: {target}")
        _promote_partial_without_overwrite(partial, target)
        return target
    except DownloadCancelled:
        raise
    except Exception as exc:
        if ((isinstance(exc, ValueError) and "SHA-256" in str(exc))
                or (isinstance(exc, OSError) and "exceeded the advertised size" in str(exc))):
            partial.unlink(missing_ok=True)
        # Keep a valid prefix only when the server can resume. Re-open through
        # the same no-follow/nonblocking descriptor path: cleanup must not hang
        # if the partial was replaced with a FIFO while handling another error.
        else:
            try:
                with _open_regular_file_readonly(partial) as check:
                    info = os.fstat(check.fileno())
                    if info.st_size < 4 or check.read(4) != b"GGUF":
                        partial.unlink(missing_ok=True)
            except (OSError, ValueError):
                # Unlink removes the directory entry itself; it never follows
                # a leaf symlink. A special-file replacement is not resumable.
                partial.unlink(missing_ok=True)
        raise
    finally:
        response.close()



_PARTIAL_DOWNLOAD_NAME = re.compile(r"^\..+\.gguf\.[0-9a-f]{24}\.part$", re.IGNORECASE)


def list_stale_partial_downloads(models_dir: str | Path, *,
                                 older_than_seconds: int = 7 * 24 * 60 * 60,
                                 now: float | None = None) -> list[dict]:
    """List old, recognisable resumable GGUF partials without following symlinks."""
    root = Path(models_dir)
    if root.is_symlink():
        raise ValueError("Model directory must not be a symbolic link.")
    root = root.resolve(strict=True)
    if not root.is_dir():
        raise ValueError("Model directory is not a directory.")
    if (not isinstance(older_than_seconds, int) or isinstance(older_than_seconds, bool)
            or older_than_seconds < 60):
        raise ValueError("Partial retention age must be at least 60 seconds.")
    current_time = time.time() if now is None else float(now)
    cutoff = current_time - older_than_seconds
    results = []
    for candidate in root.rglob(".*.part"):
        try:
            if candidate.is_symlink() or not candidate.is_file():
                continue
            relative = candidate.relative_to(root)
            if any(part.is_symlink() for part in candidate.parents if part != root):
                continue
            if not _PARTIAL_DOWNLOAD_NAME.fullmatch(candidate.name):
                continue
            info = candidate.stat(follow_symlinks=False)
            if info.st_mtime > cutoff or info.st_size < 4:
                continue
            # Pin the inspected inode: a path replacement between stat() and
            # open() must not redirect this read to a FIFO or symlink.
            flags = (os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
                     | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_CLOEXEC", 0))
            descriptor = os.open(candidate, flags)
            try:
                opened = os.fstat(descriptor)
                if not stat.S_ISREG(opened.st_mode) or opened.st_size < 4:
                    continue
                if os.read(descriptor, 4) != b"GGUF":
                    continue
                info = opened
            finally:
                os.close(descriptor)
            results.append({
                "path": relative.as_posix(), "size_bytes": info.st_size,
                "modified_at": int(info.st_mtime),
                "age_seconds": max(0, int(current_time - info.st_mtime)),
            })
        except (OSError, ValueError):
            continue
    return sorted(results, key=lambda item: (item["modified_at"], item["path"]))


def _open_model_parent(root: Path, parts: tuple[str, ...]) -> int:
    """Open a relative parent directory chain without following symlinks."""
    flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0)
    descriptor = os.open(root, flags)
    try:
        for part in parts:
            child = os.open(part, flags, dir_fd=descriptor)
            os.close(descriptor)
            descriptor = child
        return descriptor
    except Exception:
        os.close(descriptor)
        raise


def _remove_pinned_gguf(root: Path, relative: PurePosixPath, *, stale_before: float | None = None) -> int:
    """Validate and unlink a GGUF entry relative to its pinned parent directory."""
    parent_fd = _open_model_parent(root, relative.parts[:-1])
    file_fd = -1
    try:
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_CLOEXEC", 0)
        try:
            file_fd = os.open(relative.name, flags, dir_fd=parent_fd)
        except OSError as exc:
            raise ValueError("Model path is not a regular, non-symlink file.") from exc
        info = os.fstat(file_fd)
        if not stat.S_ISREG(info.st_mode):
            raise ValueError("Model path is not a regular, non-symlink file.")
        if info.st_size < 4:
            raise ValueError("GGUF file is too small to be valid.")
        if stale_before is not None and info.st_mtime > stale_before:
            raise PermissionError("Partial download is not old enough for cleanup.")
        if os.read(file_fd, 4) != b"GGUF":
            raise ValueError("File does not have a valid GGUF signature.")
        # Refuse to unlink if the directory entry changed while its descriptor
        # was being inspected. The parent descriptor remains pinned throughout.
        current = os.stat(relative.name, dir_fd=parent_fd, follow_symlinks=False)
        if (not stat.S_ISREG(current.st_mode)
                or (current.st_dev, current.st_ino) != (info.st_dev, info.st_ino)):
            raise ValueError("File changed during removal; no file was deleted.")
        os.unlink(relative.name, dir_fd=parent_fd)
        return info.st_size
    finally:
        if file_fd >= 0:
            os.close(file_fd)
        os.close(parent_fd)


def remove_stale_partial_download(models_dir: str | Path, relative_path: str, *,
                                  confirmation: str,
                                  older_than_seconds: int = 7 * 24 * 60 * 60,
                                  now: float | None = None) -> dict:
    """Delete one explicitly confirmed stale GGUF partial; never touch model files."""
    if not isinstance(relative_path, str) or not relative_path or "\\\\" in relative_path:
        raise ValueError("Partial-download path is invalid.")
    root = Path(models_dir)
    if root.is_symlink():
        raise ValueError("Model directory must not be a symbolic link.")
    root = root.resolve(strict=True)
    relative = PurePosixPath(relative_path)
    if (relative.is_absolute() or not relative.parts or ".." in relative.parts
            or not _PARTIAL_DOWNLOAD_NAME.fullmatch(relative.name)):
        raise ValueError("Partial-download path is invalid.")
    normalized = relative.as_posix()
    if confirmation != f"DELETE PARTIAL {normalized}":
        raise PermissionError("Type the exact DELETE PARTIAL <path> confirmation.")
    if (not isinstance(older_than_seconds, int) or isinstance(older_than_seconds, bool)
            or older_than_seconds < 60):
        raise ValueError("Partial-download retention period is invalid.")
    current_time = time.time() if now is None else float(now)
    size = _remove_pinned_gguf(root, relative, stale_before=current_time - older_than_seconds)
    return {"path": normalized, "size_bytes": size, "removed": True}


def remove_downloaded_model(models_dir: str | Path, relative_path: str, *,
                            active_model: str = "", confirmation: str) -> dict:
    """Remove one inactive GGUF file only; never remove directories or active models."""
    root = Path(models_dir)
    if root.is_symlink():
        raise ValueError("Model directory must not be a symbolic link.")
    root = root.resolve(strict=True)
    if not isinstance(relative_path, str) or not relative_path or "\\\\" in relative_path:
        raise ValueError("Model path is invalid.")
    relative = PurePosixPath(relative_path)
    if (relative.is_absolute() or not relative.parts or ".." in relative.parts
            or relative.suffix.casefold() != ".gguf"):
        raise ValueError("Only a relative GGUF file path can be removed.")
    normalized = relative.as_posix()
    if active_model and (normalized == active_model or relative.name == active_model):
        raise PermissionError("The currently selected model is protected and cannot be removed.")
    if confirmation != f"DELETE MODEL {normalized}":
        raise PermissionError("Type the exact DELETE MODEL <path> confirmation.")
    size = _remove_pinned_gguf(root, relative)
    return {"path": normalized, "size_bytes": size, "removed": True}


_GGUF_VALUE_FORMATS = {
    0: ("<B", 1), 1: ("<b", 1), 2: ("<H", 2), 3: ("<h", 2),
    4: ("<I", 4), 5: ("<i", 4), 6: ("<f", 4), 7: ("<?", 1),
    10: ("<Q", 8), 11: ("<q", 8), 12: ("<d", 8),
}


def inspect_gguf_file(path: str | Path) -> dict:
    """Read bounded GGUF header metadata without loading tensor data into memory."""
    candidate = Path(path)
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_CLOEXEC", 0)
    try:
        descriptor = os.open(candidate, flags)
    except OSError as exc:
        raise ValueError("Model must be a readable regular, non-symlink GGUF file.") from exc
    try:
        info = os.fstat(descriptor)
        if not stat.S_ISREG(info.st_mode):
            raise ValueError("Model must be a regular, non-symlink GGUF file.")
        size = info.st_size
        if size < 24:
            raise ValueError("GGUF file is too small to contain a valid header.")
        handle_context = os.fdopen(descriptor, "rb")
        descriptor = -1
    finally:
        if descriptor >= 0:
            os.close(descriptor)

    def read_exact(handle, length: int) -> bytes:
        if length < 0 or length > 1024 * 1024:
            raise ValueError("GGUF metadata field exceeds the safe inspection limit.")
        value = handle.read(length)
        if len(value) != length:
            raise ValueError("GGUF metadata is truncated.")
        return value

    def read_u32(handle) -> int:
        return struct.unpack("<I", read_exact(handle, 4))[0]

    def read_u64(handle) -> int:
        return struct.unpack("<Q", read_exact(handle, 8))[0]

    def skip_exact(handle, length: int) -> None:
        # Metadata is capped by its on-disk header position as well as file size.
        # Seeking lets large fixed-width arrays be skipped without allocating or
        # iterating over every tokenizer entry.
        end = handle.tell() + length
        if length < 0 or end > size or end > 16 * 1024 * 1024:
            raise ValueError("GGUF metadata header exceeds the 16 MiB inspection limit.")
        handle.seek(end)

    def read_string(handle, keep: bool = True):
        length = read_u64(handle)
        if length > 1024 * 1024:
            raise ValueError("GGUF metadata string is too large.")
        if not keep:
            skip_exact(handle, length)
            return None
        return read_exact(handle, length).decode("utf-8", errors="strict")

    def read_value(handle, value_type: int, keep: bool = True):
        if value_type == 8:
            return read_string(handle, keep)
        if value_type == 9:
            subtype = read_u32(handle)
            count = read_u64(handle)
            if subtype == 9:
                raise ValueError("Nested GGUF metadata arrays are unsupported.")
            if subtype == 8:
                # A string needs at least its 8-byte length prefix. The header
                # byte limit therefore provides a tight bound on iteration too.
                if count > (16 * 1024 * 1024) // 8:
                    raise ValueError("GGUF metadata array exceeds the safe inspection limit.")
                values = []
                for index in range(count):
                    value = read_string(handle, keep and index < 64)
                    if keep and index < 64:
                        values.append(value)
                return values if keep else None
            if subtype not in _GGUF_VALUE_FORMATS:
                raise ValueError("GGUF metadata uses an unsupported array value type.")
            fmt, item_length = _GGUF_VALUE_FORMATS[subtype]
            retained = min(count, 64) if keep else 0
            values = []
            for _ in range(retained):
                values.append(struct.unpack(fmt, read_exact(handle, item_length))[0])
            skip_exact(handle, (count - retained) * item_length)
            return values if keep else None
        if value_type not in _GGUF_VALUE_FORMATS:
            raise ValueError("GGUF metadata uses an unsupported value type.")
        fmt, length = _GGUF_VALUE_FORMATS[value_type]
        raw = read_exact(handle, length)
        return struct.unpack(fmt, raw)[0] if keep else None

    relevant = {"general.architecture", "general.name", "general.file_type", "general.quantization_version"}
    values = {}
    with handle_context as handle:
        if read_exact(handle, 4) != b"GGUF":
            raise ValueError("File does not have a GGUF signature.")
        version = read_u32(handle)
        if version not in {2, 3}:
            raise ValueError("Only GGUF version 2 or 3 headers are supported.")
        tensor_count = read_u64(handle)
        metadata_count = read_u64(handle)
        if metadata_count > 100000 or tensor_count > 10_000_000:
            raise ValueError("GGUF header counts exceed the safe inspection limits.")
        for _ in range(metadata_count):
            key = read_string(handle)
            value_type = read_u32(handle)
            keep = key in relevant or key.endswith(".context_length") or key.endswith(".block_count")
            value = read_value(handle, value_type, keep)
            if handle.tell() > 16 * 1024 * 1024:
                raise ValueError("GGUF metadata header exceeds the 16 MiB inspection limit.")
            if keep:
                values[key] = value

    architecture = values.get("general.architecture")
    context_limit = values.get(f"{architecture}.context_length") if isinstance(architecture, str) else None
    block_count = values.get(f"{architecture}.block_count") if isinstance(architecture, str) else None
    quant_match = re.search(r"(?:^|[-_])(Q[0-9]+(?:_[A-Z0-9]+)*)(?:[-_.]|$)", candidate.name.upper())
    return {
        "filename": candidate.name,
        "size_bytes": size,
        "gguf_version": version,
        "tensor_count": tensor_count,
        "name": values.get("general.name") or candidate.stem,
        "architecture": architecture,
        "quantization": quant_match.group(1) if quant_match else None,
        "file_type": values.get("general.file_type"),
        "quantization_version": values.get("general.quantization_version"),
        "context_length": context_limit if isinstance(context_limit, int) else None,
        "block_count": block_count if isinstance(block_count, int) else None,
    }
