"""Optional application-level client IP/CIDR allowlist."""
from __future__ import annotations

import ipaddress
import json
import os
import secrets
import stat
import threading
from pathlib import Path

_FILE = "allowed-networks.json"
_MAX_NETWORKS = 32
_MAX_FILE_BYTES = 16 * 1024
_LOCK = threading.RLock()


def validate_networks(value: object) -> list[str]:
    if not isinstance(value, list) or len(value) > _MAX_NETWORKS:
        raise ValueError(f"Network allowlist must contain at most {_MAX_NETWORKS} CIDR entries.")
    result = []
    for item in value:
        if not isinstance(item, str) or not item.strip():
            raise ValueError("Every network allowlist entry must be an IPv4 or IPv6 CIDR.")
        try:
            network = ipaddress.ip_network(item.strip(), strict=False)
        except ValueError as exc:
            raise ValueError(f"Invalid network CIDR: {item[:80]}") from exc
        if network.prefixlen == 0:
            raise ValueError("A default route is not a useful allowlist entry; clear the list to remove the restriction.")
        canonical = str(network)
        if canonical not in result:
            result.append(canonical)
    return sorted(result)


def _open_data_directory(data_dir: Path) -> int:
    root = Path(data_dir)
    if root.is_symlink():
        raise ValueError("Application data directory must not be a symbolic link.")
    flags = (os.O_RDONLY | getattr(os, "O_CLOEXEC", 0)
             | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0))
    try:
        descriptor = os.open(root, flags)
    except OSError as exc:
        raise ValueError("Application data directory must be a real directory.") from exc
    if not stat.S_ISDIR(os.fstat(descriptor).st_mode):
        os.close(descriptor)
        raise ValueError("Application data directory must be a real directory.")
    return descriptor


def _read_allowlist(directory_fd: int) -> list[str]:
    flags = os.O_RDONLY | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    try:
        descriptor = os.open(_FILE, flags, dir_fd=directory_fd)
    except FileNotFoundError:
        return []
    except OSError as exc:
        raise ValueError("Network allowlist must be a regular, non-symlink file.") from exc
    try:
        metadata = os.fstat(descriptor)
        if not stat.S_ISREG(metadata.st_mode) or metadata.st_size > _MAX_FILE_BYTES:
            raise ValueError("Network allowlist file is not a bounded regular file.")
        with os.fdopen(descriptor, "rb") as handle:
            descriptor = -1
            raw = handle.read(_MAX_FILE_BYTES + 1)
        if len(raw) > _MAX_FILE_BYTES:
            raise ValueError("Network allowlist file exceeds the maximum supported size.")
        payload = json.loads(raw.decode("utf-8"))
    finally:
        if descriptor >= 0:
            os.close(descriptor)
    if (not isinstance(payload, dict) or set(payload) != {"schema_version", "networks"}
            or type(payload.get("schema_version")) is not int
            or payload.get("schema_version") != 1):
        raise ValueError("Network allowlist file is invalid or unsupported.")
    return validate_networks(payload.get("networks"))


def read_allowed_networks(data_dir: Path) -> list[str]:
    with _LOCK:
        directory_fd = _open_data_directory(data_dir)
        try:
            return _read_allowlist(directory_fd)
        finally:
            os.close(directory_fd)


def client_allowed(data_dir: Path, client_ip: str) -> bool:
    networks = read_allowed_networks(data_dir)
    if not networks:
        return True
    address = ipaddress.ip_address(client_ip)
    return any(address in ipaddress.ip_network(network) for network in networks)


def save_allowed_networks(data_dir: Path, networks: object, client_ip: str, confirmation: str) -> list[str]:
    if confirmation != "APPLY NETWORK ALLOWLIST":
        raise PermissionError("Type APPLY NETWORK ALLOWLIST to confirm.")
    clean = validate_networks(networks)
    address = ipaddress.ip_address(client_ip)
    if clean and not any(address in ipaddress.ip_network(network) for network in clean):
        raise ValueError("The new allowlist must include your current client IP or you could lock yourself out.")
    root = Path(data_dir)
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    with _LOCK:
        directory_fd = _open_data_directory(root)
        temporary_name = f".allowed-networks-{secrets.token_hex(12)}.tmp"
        descriptor = -1
        try:
            flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0)
            descriptor = os.open(temporary_name, flags, 0o600, dir_fd=directory_fd)
            with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
                descriptor = -1
                os.fchmod(handle.fileno(), 0o600)
                json.dump({"schema_version": 1, "networks": clean}, handle, indent=2)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary_name, _FILE, src_dir_fd=directory_fd, dst_dir_fd=directory_fd)
            os.fsync(directory_fd)
        except Exception:
            if descriptor >= 0:
                os.close(descriptor)
            try:
                os.unlink(temporary_name, dir_fd=directory_fd)
            except OSError:
                pass
            raise
        finally:
            os.close(directory_fd)
    return clean
