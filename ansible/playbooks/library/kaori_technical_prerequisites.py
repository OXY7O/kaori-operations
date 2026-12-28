"""Bounded passive prerequisites for a disabled source candidate.

Only fixed local procfs and resolver files are read. No commands, network
connections, privilege escalation, writes, or arbitrary module arguments.
Never emit raw file data, addresses, process details, or readiness claims.
"""
from __future__ import annotations

import ipaddress
import os
import re
from typing import Any

_MAX_BYTES = 65536
_MAX_LINES = 4096
_MAX_MODULE_INDEX_BYTES = 1024 * 1024
_TCP = frozenset({22, 2379, 2380, 6443, 10250, 10257, 10259})
_UDP = frozenset({4789})
_MODULES = frozenset({"br_netfilter", "overlay", "vxlan", "ip_vs"})
_TABLES = {
    "tcp4": "/proc/net/tcp",
    "tcp6": "/proc/net/tcp6",
    "udp4": "/proc/net/udp",
    "udp6": "/proc/net/udp6",
}


def _bounded_read(path: str, *, maximum: int = _MAX_BYTES) -> bytes | None:
    try:
        with open(path, "rb") as stream:
            data = stream.read(maximum + 1)
        return data if len(data) <= maximum else None
    except OSError:
        return None


def _lines(wire: bytes | None) -> list[str]:
    if not isinstance(wire, bytes) or len(wire) > _MAX_BYTES:
        raise ValueError("observation unavailable")
    rows = wire.decode("ascii").splitlines()
    if len(rows) > _MAX_LINES:
        raise ValueError("observation unavailable")
    return rows


def normalize_service_manager(wire: bytes | None) -> dict[str, Any]:
    try:
        rows = _lines(wire)
        if len(rows) != 1 or re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", rows[0]) is None:
            raise ValueError("service manager unavailable")
        return {"state": "observed", "systemd": rows[0] == "systemd"}
    except (ValueError, TypeError):
        return {"state": "unknown", "systemd": None}


def normalize_cgroup(wire: bytes | None) -> dict[str, Any]:
    try:
        root_types = []
        has_v1 = False
        for row in _lines(wire):
            left, right = row.split(" - ", 1)
            fields, filesystem = left.split(), right.split()
            if len(fields) < 6 or len(filesystem) < 3:
                raise ValueError("mount information unavailable")
            mountpoint, kind = fields[4], filesystem[0]
            if mountpoint == "/sys/fs/cgroup":
                root_types.append(kind)
            if mountpoint.startswith("/sys/fs/cgroup/") and kind == "cgroup":
                has_v1 = True
        if root_types == ["cgroup2"] and not has_v1:
            return {"state": "observed", "mode": "v2"}
        if root_types == ["cgroup"] or (root_types == ["tmpfs"] and has_v1):
            return {"state": "observed", "mode": "v1_or_hybrid"}
    except (ValueError, TypeError):
        pass
    return {"state": "unknown", "mode": None}


def normalize_swap(wire: bytes | None) -> dict[str, Any]:
    try:
        rows = _lines(wire)
        if not rows or rows[0].split() != ["Filename", "Type", "Size", "Used", "Priority"]:
            raise ValueError("swap information unavailable")
        count = 0
        for row in rows[1:]:
            if not row.strip():
                continue
            fields = row.split()
            if len(fields) != 5 or fields[1] not in {"partition", "file"}:
                raise ValueError("swap information unavailable")
            size, used, _priority = map(int, fields[2:])
            if not 0 <= used <= size or size <= 0:
                raise ValueError("swap information unavailable")
            count += 1
        return {"state": "observed", "active_count": count}
    except (ValueError, TypeError):
        return {"state": "unknown", "active_count": None}


def normalize_resolver(wire: bytes | None) -> dict[str, Any]:
    addresses = set()
    try:
        for row in _lines(wire):
            fields = row.split("#", 1)[0].split(";", 1)[0].split()
            if fields and fields[0] == "nameserver":
                if len(fields) != 2:
                    raise ValueError("resolver information unavailable")
                address = ipaddress.ip_address(fields[1])
                if address.is_unspecified or address.is_multicast:
                    raise ValueError("resolver information unavailable")
                addresses.add(address)
        return {"state": "observed", "nameserver_count": len(addresses)}
    except (ValueError, TypeError):
        return {"state": "unknown", "nameserver_count": None}


def normalize_ports(tables: object) -> dict[str, Any]:
    occupied = set()
    nodeports = set()
    try:
        if not isinstance(tables, dict) or set(tables) != set(_TABLES):
            raise ValueError("socket observation unavailable")
        for kind in _TABLES:
            rows = _lines(tables[kind])
            if not rows:
                raise ValueError("socket observation unavailable")
            header = rows[0].split()
            if len(header) < 4 or header[:2] != ["sl", "local_address"] or header[3] != "st":
                raise ValueError("socket observation unavailable")
            for row in rows[1:]:
                if not row.strip():
                    continue
                fields = row.split()
                width = 8 if kind.endswith("4") else 32
                if len(fields) < 4 or re.fullmatch(rf"[0-9A-Fa-f]{{{width}}}:[0-9A-Fa-f]{{4}}", fields[1]) is None:
                    raise ValueError("socket observation unavailable")
                if re.fullmatch(r"[0-9A-Fa-f]{2}", fields[3]) is None:
                    raise ValueError("socket observation unavailable")
                protocol = kind[:3]
                port = int(fields[1].rsplit(":", 1)[1], 16)
                if protocol == "tcp" and fields[3].upper() != "0A":
                    continue
                if protocol == "tcp" and 30000 <= port <= 32767:
                    nodeports.add(port)
                if port in (_TCP if protocol == "tcp" else _UDP):
                    occupied.add((protocol, port))
        return {"state": "observed",
                "occupied": [f"{protocol}:{port}" for protocol, port in sorted(occupied)],
                "tcp_nodeport_occupied_count": len(nodeports)}
    except (ValueError, TypeError):
        return {"state": "unknown", "occupied": [], "tcp_nodeport_occupied_count": None}


def normalize_kernel(filesystems: bytes | None, modules: bytes | None) -> dict[str, Any]:
    try:
        files = set()
        for row in _lines(filesystems):
            fields = row.split()
            if len(fields) not in (1, 2) or (len(fields) == 2 and fields[0] != "nodev"):
                raise ValueError("kernel observation unavailable")
            files.add(fields[-1])
        if not files:
            raise ValueError("kernel observation unavailable")
        loaded = set()
        for row in _lines(modules):
            fields = row.split()
            if len(fields) < 6 or not fields[1].isdigit() or not fields[2].isdigit():
                raise ValueError("kernel observation unavailable")
            if fields[0] in _MODULES:
                loaded.add(fields[0])
        return {"state": "observed", "overlay_filesystem_listed": "overlay" in files,
                "modules_listed": sorted(loaded)}
    except (ValueError, TypeError):
        return {"state": "unknown", "overlay_filesystem_listed": None, "modules_listed": []}


def _kernel_release() -> str | None:
    release = os.uname().release
    if re.fullmatch(r"[A-Za-z0-9_.+-]{1,128}", release) is None or release in {".", ".."}:
        return None
    return release


def _module_index(wire: bytes | None, *, dependency: bool) -> set[str]:
    if not isinstance(wire, bytes) or len(wire) > _MAX_MODULE_INDEX_BYTES:
        raise ValueError("module index unavailable")
    rows = wire.decode("ascii").splitlines()
    if len(rows) > 32768:
        raise ValueError("module index unavailable")
    found = set()
    for row in rows:
        if not row:
            continue
        if dependency:
            path, sep, _dependencies = row.partition(":")
            if not sep:
                raise ValueError("module index unavailable")
        else:
            path = row
        segments = path.split("/")
        if (len(segments) < 2 or any(item in ("", ".", "..") for item in segments)
                or re.fullmatch(r"[A-Za-z0-9_./+-]{1,512}", path) is None):
            raise ValueError("module index unavailable")
        match = re.fullmatch(r"([A-Za-z0-9_-]+)\.ko(?:\.(?:zst|xz|gz))?", segments[-1])
        if match is None:
            raise ValueError("module index unavailable")
        name = match.group(1).replace("-", "_")
        if name in _MODULES:
            found.add(name)
    return found


def normalize_module_availability(builtin: bytes | None, dependencies: bytes | None) -> dict[str, Any]:
    """Kernel-index evidence only, not proof a module has been loaded."""
    try:
        found = _module_index(builtin, dependency=False) | _module_index(dependencies, dependency=True)
        return {"state": "observed", "modules_available": sorted(found)}
    except (ValueError, TypeError):
        return {"state": "unknown", "modules_available": []}


def _current_module_availability() -> dict[str, Any]:
    release = _kernel_release()
    if release is None:
        return normalize_module_availability(None, None)
    base = f"/lib/modules/{release}"
    return normalize_module_availability(
        _bounded_read(f"{base}/modules.builtin", maximum=_MAX_MODULE_INDEX_BYTES),
        _bounded_read(f"{base}/modules.dep", maximum=_MAX_MODULE_INDEX_BYTES),
    )


def collect() -> dict[str, Any]:
    return {
        "prerequisites_contract": "linux.remote_preflight.technical_prerequisites.v1",
        "service_manager": normalize_service_manager(_bounded_read("/proc/1/comm")),
        "cgroup": normalize_cgroup(_bounded_read("/proc/self/mountinfo")),
        "swap": normalize_swap(_bounded_read("/proc/swaps")),
        "resolver": normalize_resolver(_bounded_read("/etc/resolv.conf")),
        "ports": normalize_ports({kind: _bounded_read(path) for kind, path in _TABLES.items()}),
        "kernel": normalize_kernel(_bounded_read("/proc/filesystems"), _bounded_read("/proc/modules")),
        "module_availability": _current_module_availability(),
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
