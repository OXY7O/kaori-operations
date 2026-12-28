from __future__ import annotations

import importlib.util
import hashlib
import json
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml

from automation.preflight import DEMO_INVENTORY, PreflightDenied, validate_manifest

ROOT = Path(__file__).resolve().parents[1]
POLICY = ROOT / "kubernetes/self-managed/profiles/kubespray-v2.32.0-technical-policy-v1.json"
MANIFEST = ROOT / "automation/technical_preflight_extended_candidate.json"
PLAYBOOK = ROOT / "ansible/playbooks/linux_technical_preflight_extended.yml"
MODULE = PLAYBOOK.parent / "library/kaori_technical_prerequisites.py"


def _collector():
    spec = importlib.util.spec_from_file_location("kaori_technical_prerequisites", MODULE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _table(*rows):
    return ("sl local_address rem_address st\n" + "\n".join(rows) + "\n").encode()


class TechnicalPolicyTests(unittest.TestCase):
    def test_policy_is_scoped_to_exact_pinned_upstream_and_disabled_profile(self):
        policy = json.loads(POLICY.read_text())
        self.assertEqual(policy["upstream"], {
            "repository": "kubernetes-sigs/kubespray",
            "commit": "9751ea6f63244e433a7a6263d9ecf381e57bb8e9",
            "blobs": {
                "docs/operations/port-requirements.md": "4a2f06309cb2b3cd492f683aacd78534c8d5ff3c",
                "roles/kubernetes/preinstall/tasks/0040-verify-settings.yml": "2afd0b8d22980060ad595efb14015bb12c21ba4e",
                "roles/kubespray_defaults/defaults/main/main.yml": "7217d96ab6d50b98028b3498414886de34d84c64",
                "roles/kubespray_defaults/vars/main/checksums.yml": "210f4229bb9341e7915120c266b5da74918133d5",
                "roles/network_plugin/calico_defaults/defaults/main.yml": "3ab5cf93331660ab46101734f8b30d36f2bcb50c",
                "inventory/sample/group_vars/k8s_cluster/k8s-cluster.yml": "36b6338ae0a1eb9d567ac8f94bca50f0faceb7b4",
            },
        })
        self.assertEqual(policy["proposed_profile"], {
            "kube_version": "1.36.4", "container_manager": "containerd", "kube_network_plugin": "calico",
            "calico_network_backend": "vxlan", "calico_vxlan_mode": "Always",
            "calico_ipip_mode": "Never", "typha_enabled": False,
            "calico_wireguard_enabled": False, "kube_proxy_mode": "ipvs",
            "etcd_deployment_type": "host", "etcd_member_count": 1,
            "control_plane_count": 1, "worker_count": 2, "high_availability": False,
            "kubelet_fail_cgroup_v1": True,
        })
        self.assertEqual(policy["observed_ports"], {
            "tcp": [22, 2379, 2380, 6443, 10250, 10257, 10259],
            "udp": [4789], "tcp_nodeport_range": [30000, 32767],
        })
        self.assertEqual(policy["prospective_peer_paths"], [
            {"kind": "api", "source": "worker", "destination": "control_plane", "protocol": "tcp", "port": 6443},
            {"kind": "kubelet", "source": "control_plane", "destination": "worker", "protocol": "tcp", "port": 10250},
            {"kind": "vxlan", "source": "all_distinct", "destination": "all_distinct", "protocol": "udp", "port": 4789},
        ])
        self.assertEqual(policy["local_only_preinstall_review_ports"], {
            "control_plane": ["tcp:2379", "tcp:2380", "tcp:6443", "tcp:10250", "tcp:10257", "tcp:10259", "udp:4789"],
            "worker": ["tcp:10250", "udp:4789"],
        })
        self.assertEqual(policy["clock_candidate_policy"], {
            "max_skew_ms": 5000, "max_reference_window_ms": 5000,
            "reference": "independent_authenticated_observer", "status": "proposed_kaori_review_policy",
        })
        self.assertIs(policy["execution_enabled"], False)
        self.assertIs(policy["mutation_authorized"], False)
        self.assertIs(policy["full_preflight_verified"], False)

    def test_extended_candidate_has_only_two_fixed_argument_free_tasks(self):
        manifest = json.loads(MANIFEST.read_text())
        self.assertEqual(set(manifest), {
            "schema_version", "kind", "operation", "playbook", "modules", "mode", "become",
            "execution_enabled", "mutation_authorized", "inventory", "limit", "technical_profile",
            "technical_policy", "target", "observations_contract", "prerequisites_contract",
            "coverage", "technical_policy_blob", "technical_profile_blob",
        })
        for key in ("technical_policy", "technical_profile"):
            content = (ROOT / manifest[key]).read_bytes()
            self.assertEqual(manifest[key + "_blob"], hashlib.sha1(
                f"blob {len(content)}".encode() + bytes([0]) + content).hexdigest())
        self.assertEqual(manifest["operation"], "linux.remote_preflight.technical.v3")
        self.assertIs(manifest["execution_enabled"], False)
        self.assertIs(manifest["mutation_authorized"], False)
        self.assertIs(manifest["become"], False)
        self.assertEqual(manifest["coverage"], "local_passive_observations_only")
        self.assertEqual(manifest["limit"], "kaori_technical_pilot")
        play = yaml.safe_load(PLAYBOOK.read_text())
        self.assertEqual(len(play), 1)
        self.assertEqual(set(play[0]), {"name", "hosts", "gather_facts", "become",
                                      "strategy", "serial", "any_errors_fatal", "tasks"})
        self.assertEqual(play[0]["hosts"], "kaori_technical_pilot")
        self.assertIs(play[0]["become"], False)
        self.assertIs(play[0]["gather_facts"], False)
        self.assertEqual(play[0]["serial"], 1)
        tasks = play[0]["tasks"]
        self.assertEqual(len(tasks), 2)
        for task, module in zip(tasks, ("kaori_technical_observations", "kaori_technical_prerequisites")):
            self.assertEqual(set(task), {"name", module, "timeout"})
            self.assertEqual(task[module], {})
            self.assertEqual(task["timeout"], 15)
        with self.assertRaises(PreflightDenied):
            validate_manifest(ROOT, operation=manifest["operation"],
                              inventory=DEMO_INVENTORY, limit=manifest["limit"])


class PrerequisiteObservationTests(unittest.TestCase):
    def test_systemd_cgroup_swap_and_dns_config_readbacks_do_not_claim_operational_readiness(self):
        m = _collector()
        self.assertEqual(m.normalize_service_manager(b"systemd\n"), {"state": "observed", "systemd": True})
        self.assertEqual(m.normalize_service_manager(None), {"state": "unknown", "systemd": None})
        self.assertEqual(m.normalize_cgroup(b"29 23 0:26 / /sys/fs/cgroup ro - cgroup2 cgroup rw\n"),
                         {"state": "observed", "mode": "v2"})
        self.assertEqual(m.normalize_cgroup(b"29 23 0:26 / /sys/fs/cgroup ro - tmpfs tmpfs rw\n"),
                         {"state": "unknown", "mode": None})
        header = b"Filename Type Size Used Priority\n"
        self.assertEqual(m.normalize_swap(header), {"state": "observed", "active_count": 0})
        self.assertEqual(m.normalize_swap(header + b"/dev/example partition 1024 0 -2\n"),
                         {"state": "observed", "active_count": 1})
        resolver = m.normalize_resolver(b"nameserver 192.0.2.1\nnameserver 192.0.2.1\nnameserver 2001:db8::1\n")
        self.assertEqual(resolver, {"state": "observed", "nameserver_count": 2})
        self.assertNotIn("192.0.2", str(resolver))

    def test_unavailable_or_malformed_observations_remain_unknown(self):
        m = _collector()
        for value in (None, b"invalid", b" " * 65537):
            self.assertEqual(m.normalize_cgroup(value)["state"], "unknown")
            self.assertEqual(m.normalize_swap(value)["state"], "unknown")
        self.assertEqual(m.normalize_resolver(b"nameserver bad_ip")["state"], "unknown")
        self.assertEqual(m.normalize_resolver(None)["state"], "unknown")

    def test_port_occupancy_is_passive_protocol_specific_and_redacted(self):
        m = _collector()
        tables = {
            "tcp4": _table("0: 00000000:0016 00000000:0000 0A",
                           "1: 00000000:192B 00000000:0000 0A",
                           "2: 00000000:7530 00000000:0000 0A",
                           "3: 00000000:27FA 00000000:0000 01"),
            "tcp6": _table("0: 00000000000000000000000000000000:192B 00000000000000000000000000000000:0000 0A"),
            "udp4": _table("0: 00000000:12B5 00000000:0000 07"),
            "udp6": _table(),
        }
        result = m.normalize_ports(tables)
        self.assertEqual(result, {"state": "observed", "occupied": ["tcp:22", "tcp:6443", "udp:4789"],
                                  "tcp_nodeport_occupied_count": 1})
        self.assertNotIn("00000000", str(result))
        tables["tcp6"] = None
        self.assertEqual(m.normalize_ports(tables)["state"], "unknown")

    def test_kernel_module_not_loaded_is_not_inferred_unsupported(self):
        m = _collector()
        result = m.normalize_kernel(b"nodev\toverlay\n", b"vxlan 123 0 - Live 0x0\n")
        self.assertEqual(result, {"state": "observed", "overlay_filesystem_listed": True,
                                 "modules_listed": ["vxlan"]})
        self.assertNotIn("unsupported", str(result))

    def test_not_loaded_but_present_kernel_module_is_qualified_as_available_observation(self):
        m = _collector()
        builtin = b"kernel/net/bridge/br_netfilter.ko\nkernel/fs/overlayfs/overlay.ko\n"
        dependencies = b"kernel/drivers/net/vxlan/vxlan.ko.xz: kernel/net/udp_tunnel.ko.xz\nkernel/net/netfilter/ipvs/ip_vs.ko.zst:\n"
        result = m.normalize_module_availability(builtin, dependencies)
        self.assertEqual(result, {"state": "observed", "modules_available": [
            "br_netfilter", "ip_vs", "overlay", "vxlan"]})
        self.assertEqual(m.normalize_module_availability(None, dependencies)["state"], "unknown")
        self.assertEqual(m.normalize_module_availability(b"../unsafe.ko", dependencies)["state"], "unknown")

    def test_collector_has_no_dynamic_parameters_and_retains_negative_authority_flags(self):
        m = _collector()
        with patch.object(m, "_bounded_read", return_value=None) as read, patch.object(m, "_kernel_release", return_value=None):
            result = m.collect()
        self.assertEqual({call.args[0] for call in read.call_args_list}, {
            "/proc/1/comm", "/proc/self/mountinfo", "/proc/swaps", "/etc/resolv.conf",
            "/proc/net/tcp", "/proc/net/tcp6", "/proc/net/udp", "/proc/net/udp6",
            "/proc/filesystems", "/proc/modules",
        })
        self.assertEqual(result["ports"]["state"], "unknown")
        self.assertIs(result["full_preflight_verified"], False)
        self.assertIs(result["execution_authorized"], False)
        self.assertIs(result["mutation_authorized"], False)
