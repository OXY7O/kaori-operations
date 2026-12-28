"""Non-executable, separately versioned technical preflight profile.

The existing v1 and provisioning candidate remain narrow and unchanged.
Source qualification is not live host, runtime, or Apply admission.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from automation.kubespray_profile import ProfileDenied, _expected_profile

_TECHNICAL_PROFILE = "kubernetes/self-managed/profiles/kubespray-v2.32.0-technical-v2.json"


def _expected_technical_profile() -> dict[str, Any]:
    profile = _expected_profile()
    profile["profile_key"] = "kubespray-self-managed-nonprod-technical-v2"
    profile["pilot"]["supported_os"].append({"distribution": "CentOSStream", "release": "10"})
    return profile


def qualify_technical_profile(root: Path) -> dict[str, str]:
    """Validate only exact candidate source; never return a runtime command."""
    try:
        root = root.resolve(strict=True)
        path = root / _TECHNICAL_PROFILE
        if path.resolve(strict=True) != path or not path.is_file() or path.stat().st_size > 16384:
            raise ProfileDenied("Technical profile path is unqualified")
        raw = json.loads(path.read_text(encoding="utf-8"))
        if json.dumps(raw, sort_keys=True) != json.dumps(_expected_technical_profile(), sort_keys=True):
            raise ProfileDenied("Technical profile is not the exact disabled candidate")
    except (OSError, ValueError, TypeError, RecursionError) as exc:
        raise ProfileDenied("Invalid technical preflight source profile") from exc
    return {
        "profile_key": raw["profile_key"],
        "upstream_sha": raw["upstream"]["commit"],
        "status": "requires_provider_evidence",
        "execution_enabled": "false",
    }
