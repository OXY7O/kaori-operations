"""Read-only qualification of a version-pinned public Kubespray pilot profile.

This module never constructs an inventory, accepts SSH material or invokes Ansible.
A valid profile still requires authoritative provider evidence and Human Approval.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

_PROFILE = "kubernetes/self-managed/profiles/kubespray-v2.32.0-pilot.json"


class ProfileDenied(ValueError):
    """Unapproved or mutating profile data cannot be treated as executable."""


def _expected_profile() -> dict[str, Any]:
    return {
        "schema_version": 1,
        "kind": "self_managed_kubernetes_compatibility_profile",
        "profile_key": "kubespray-self-managed-nonprod-pilot-v1",
        "execution_enabled": False,
        "mutation_authorized": False,
        "upstream": {
            "repository": "kubernetes-sigs/kubespray",
            "release": "v2.32.0",
            "commit": "9751ea6f63244e433a7a6263d9ecf381e57bb8e9",
            "kubernetes_default_minor": "1.36",
            "ansible_distribution": "12.3.0",
            "ansible_core_requirement": ">=2.19.0,<2.20.0",
        },
        "pilot": {
            "management": "self_managed",
            "environment": "nonproduction",
            "host_allocation": "existing_vm_or_bare_metal",
            "control_plane_count": 1,
            "worker_count": 2,
            "high_availability": False,
            "supported_os": [
                {"distribution": "OracleLinux", "release": "9"},
                {"distribution": "Ubuntu", "release": "24.04"},
            ],
            "inventory": "runtime_governed_not_stored_in_public_git",
        },
        "readiness": {
            "result_when_static_valid": "requires_provider_evidence",
            "required_provider_gates": [
                "asset_identity",
                "ssh_host_key_and_reachability",
                "host_os_compatibility",
                "dns_time_and_ports",
                "cidr_overlap_readback",
                "capacity_and_backup_recovery_owner",
                "source_and_execution_environment_digest",
                "rbac_risk_approval_window",
            ],
        },
    }


def qualify_static_profile(root: Path) -> dict[str, str]:
    """Fail closed on unreviewed profile content without exposing raw data."""
    root = root.resolve(strict=True)
    path = (root / _PROFILE).resolve(strict=True)
    if not path.is_file() or not path.is_relative_to(root):
        raise ProfileDenied("Profile file must be inside approved Git checkout")
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, OSError) as exc:
        raise ProfileDenied("Invalid Kubernetes profile document") from exc
    if raw != _expected_profile():
        raise ProfileDenied("Profile is not the approved non-executable upstream support matrix")
    return {
        "profile_key": raw["profile_key"],
        "upstream_sha": raw["upstream"]["commit"],
        "status": "requires_provider_evidence",
        "execution_enabled": "false",
    }

_PROVISION_CANDIDATE = "kubernetes/self-managed/profiles/kubespray-v2.32.0-provision-candidate.json"


def _expected_provision_candidate() -> dict[str, Any]:
    compatibility = _expected_profile()
    return {
        "schema_version": 1,
        "kind": "self_managed_kubernetes_provisioning_source_candidate",
        "profile_key": "kubespray-self-managed-nonprod-provision-v1",
        "compatibility_profile": compatibility["profile_key"],
        "execution_enabled": False,
        "mutation_authorized": False,
        "upstream": {
            **{key: compatibility["upstream"][key] for key in ("repository", "release", "commit")},
            "entrypoint": "cluster.yml",
            "required_blobs": {
                "cluster.yml": "7190af45fea2ff28720c729576a6efa46f8dfbb0",
                "playbooks/cluster.yml": "1bdba4556ea6311a70ddb63e0d3cb60dd39d27f8",
                "requirements.txt": "c0075ad1b48381f9326c49a0b6c57c3b635e7c0c",
                "roles/kubespray_defaults/defaults/main/main.yml": "7217d96ab6d50b98028b3498414886de34d84c64",
                "roles/kubespray_defaults/vars/main/checksums.yml": "210f4229bb9341e7915120c266b5da74918133d5",
                "inventory/sample/group_vars/k8s_cluster/k8s-cluster.yml": "36b6338ae0a1eb9d567ac8f94bca50f0faceb7b4",
            },
        },
        "pilot": {**compatibility["pilot"], "etcd_member_count": 1},
        "proposed_fixed_variables": {
            "kube_version": "1.36.4",
            "container_manager": "containerd",
            "kube_network_plugin": "calico",
            "kube_network_plugin_multus": False,
            "kube_proxy_mode": "ipvs",
            "etcd_deployment_type": "host",
            "kube_apiserver_port": 6443,
            "kubeconfig_localhost": False,
        },
        "toolchain": {
            "ansible_distribution": compatibility["upstream"]["ansible_distribution"],
            "ansible_core": "2.19.15",
            "ansible_runner": "2.4.3",
            "execution_environment_admitted": False,
        },
        "admission": {
            "status": "pending_independent_admission",
            "required": [
                "independent_source_acceptance",
                "measured_execution_environment",
                "exact_host_and_credential_scope",
                "full_read_only_preflight",
                "immutable_plan_and_independent_approval",
                "persistent_target_exclusion",
                "independent_kubernetes_api_verification",
            ],
            "allow_arbitrary_extra_vars": False,
            "allow_alternative_playbook": False,
        },
    }


def qualify_provisioning_candidate(root: Path) -> dict[str, str]:
    """Check a proposed source contract only; never invoke or return a command."""
    qualify_static_profile(root)
    root = root.resolve(strict=True)
    path = root / _PROVISION_CANDIDATE
    try:
        if path.resolve(strict=True) != path or not path.is_file() or path.stat().st_size > 16384:
            raise ProfileDenied("Provisioning candidate path is unqualified")
        raw = json.loads(path.read_text(encoding="utf-8"))
        # Canonical JSON comparison distinguishes boolean, integer and float
        # values unlike Python structural equality.
        if json.dumps(raw, sort_keys=True) != json.dumps(_expected_provision_candidate(), sort_keys=True):
            raise ProfileDenied("Provisioning candidate differs from the proposed fixed source contract")
    except (OSError, TypeError, ValueError, RecursionError) as exc:
        raise ProfileDenied("Invalid provisioning source candidate") from exc
    return {
        "profile_key": raw["profile_key"],
        "upstream_sha": raw["upstream"]["commit"],
        "status": "pending_independent_admission",
        "execution_enabled": "false",
    }
