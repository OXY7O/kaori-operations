"""Passive Linux observations for a disabled technical preflight candidate.

No arguments, shell, network probes, privilege escalation or writes. Raw
command output is bounded, normalized in memory and not returned. The
future admitted worker must protect the normalized host observations too.
"""
from __future__ import annotations

import ipaddress
import json
import os
import selectors
import subprocess
import time
from typing import Any

_MAX_BYTES = 65536
_MAX_ENTRIES = 512
_IP = ("/usr/sbin/ip", "/usr/bin/ip", "/sbin/ip", "/bin/ip")
_CLOCK = ("/usr/bin/timedatectl", "/bin/timedatectl")


def capture(argv: tuple[str, ...], *, timeout: float = 3.0) -> bytes | None:
    """Internal fixed-command capture; never log stderr or retain oversized output."""
    deadline = time.monotonic() + timeout
    data = bytearray()
    try:
        with subprocess.Popen(
            argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, close_fds=True,
        ) as process:
            try:
                with selectors.DefaultSelector() as selector:
                    selector.register(process.stdout, selectors.EVENT_READ)
                    while True:
                        remaining = deadline - time.monotonic()
                        if remaining <= 0 or not selector.select(remaining):
                            return None
                        chunk = os.read(process.stdout.fileno(), _MAX_BYTES + 1 - len(data))
                        if not chunk:
                            break
                        data.extend(chunk)
                        if len(data) > _MAX_BYTES:
                            return None
                if process.wait(timeout=max(0, deadline - time.monotonic())) != 0:
                    return None
                return bytes(data)
            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait()
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None


def _rows(wire: bytes | None) -> list[dict[str, Any]]:
    if not isinstance(wire, bytes) or not 0 < len(wire) <= _MAX_BYTES:
        raise ValueError("observation unavailable")
    value = json.loads(wire)
    if (not isinstance(value, list) or not 1 <= len(value) <= _MAX_ENTRIES
            or any(not isinstance(item, dict) for item in value)):
        raise ValueError("observation unavailable")
    return value


def normalize_interfaces(wire: bytes | None) -> dict[str, Any]:
    addresses: set[str] = set()
    count = 0
    try:
        for row in _rows(wire):
            entries = row.get("addr_info")
            if not isinstance(entries, list) or len(entries) > _MAX_ENTRIES:
                raise ValueError("interface observation unavailable")
            for entry in entries:
                count += 1
                if (count > _MAX_ENTRIES or not isinstance(entry, dict)
                        or entry.get("family") != "inet"
                        or not isinstance(entry.get("local"), str)
                        or type(entry.get("prefixlen")) is not int
                        or not 0 <= entry["prefixlen"] <= 32):
                    raise ValueError("interface observation unavailable")
                interface = ipaddress.IPv4Interface(f"{entry['local']}/{entry['prefixlen']}")
                if not interface.ip.is_loopback:
                    addresses.add(str(interface))
        if not addresses:
            raise ValueError("no non-loopback address")
    except (ValueError, TypeError, RecursionError):
        return {"state": "unknown", "addresses": []}
    return {"state": "observed", "addresses": sorted(addresses)}


def normalize_routes(wire: bytes | None) -> dict[str, Any]:
    networks: set[str] = set()
    try:
        for row in _rows(wire):
            destination = row.get("dst")
            if destination == "default":
                continue
            if not isinstance(destination, str):
                raise ValueError("route observation unavailable")
            network = ipaddress.IPv4Network(destination, strict=True)
            if network.prefixlen != 0:
                networks.add(str(network))
    except (ValueError, TypeError, RecursionError):
        return {"state": "unknown", "networks": []}
    return {"state": "observed", "networks": sorted(networks)}


def normalize_clock(wire: bytes | None, epoch_ms: int) -> dict[str, Any]:
    sync = {b"yes": True, b"no": False}.get(wire.strip()) if isinstance(wire, bytes) else None
    return {
        "state": "observed" if sync is not None else "unknown",
        "synchronized": sync,
        "observed_epoch_ms": epoch_ms,
    }


def _fixed_program(paths: tuple[str, ...]) -> str | None:
    return next((path for path in paths if os.path.isfile(path) and os.access(path, os.X_OK)), None)


def collect() -> dict[str, Any]:
    ip = _fixed_program(_IP)
    clock = _fixed_program(_CLOCK)
    addresses = capture((ip, "-j", "-4", "address", "show")) if ip else None
    routes = capture((ip, "-j", "-4", "route", "show", "table", "all")) if ip else None
    sync = capture((clock, "show", "--property=NTPSynchronized", "--value")) if clock else None
    return {
        "observations_contract": "linux.remote_preflight.technical_observations.v1",
        "interfaces": normalize_interfaces(addresses),
        "routes": normalize_routes(routes),
        "clock": normalize_clock(sync, time.time_ns() // 1_000_000),
        "effective_uid": os.geteuid(),
        "full_preflight_verified": False,
        "execution_authorized": False,
        "mutation_authorized": False,
    }


def main() -> None:
    from ansible.module_utils.basic import AnsibleModule

    module = AnsibleModule(argument_spec={}, supports_check_mode=True)
    module.exit_json(changed=False, **collect())


if __name__ == "__main__":
    main()
