"""Optional application-level client IP/CIDR allowlist."""
from __future__ import annotations

import ipaddress
import json
import os
import tempfile
from pathlib import Path

_FILE = "allowed-networks.json"
_MAX_NETWORKS = 32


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


def read_allowed_networks(data_dir: Path) -> list[str]:
    path = Path(data_dir) / _FILE
    if path.is_symlink():
        raise ValueError("Network allowlist file must not be a symbolic link.")
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return []
    if not isinstance(payload, dict) or payload.get("schema_version") != 1:
        raise ValueError("Network allowlist file is invalid or unsupported.")
    return validate_networks(payload.get("networks"))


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
    path = root / _FILE
    if path.is_symlink():
        raise ValueError("Network allowlist file must not be a symbolic link.")
    fd, temporary = tempfile.mkstemp(prefix=".allowed-networks-", dir=root)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump({"schema_version": 1, "networks": clean}, handle, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temporary, 0o600)
        os.replace(temporary, path)
        os.chmod(path, 0o600)
    except Exception:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise
    return clean
