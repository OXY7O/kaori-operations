from __future__ import annotations

import importlib.util
import json
import sys
import unittest
from unittest.mock import patch
from pathlib import Path

import yaml

from automation.preflight import DEMO_INVENTORY, PreflightDenied, validate_manifest

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "automation/technical_preflight_candidate.json"
PLAYBOOK = ROOT / "ansible/playbooks/linux_technical_preflight.yml"
MODULE = PLAYBOOK.parent / "library/kaori_technical_observations.py"


def _collector():
    spec = importlib.util.spec_from_file_location("kaori_technical_observations", MODULE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TechnicalCandidateSourceTests(unittest.TestCase):
    def test_distinct_disabled_operation_has_exact_fixed_tasks(self):
        candidate = json.loads(MANIFEST.read_text())
        self.assertEqual(candidate, {
            "schema_version": 1,
            "kind": "remote_technical_preflight_source_candidate",
            "operation": "linux.remote_preflight.technical.v2",
            "playbook": "ansible/playbooks/linux_technical_preflight.yml",
            "module": "ansible/playbooks/library/kaori_technical_observations.py",
            "mode": "read_only",
            "become": False,
            "execution_enabled": False,
            "mutation_authorized": False,
            "inventory": "canonical_kaori_worker_generated",
            "limit": "kaori_technical_pilot",
            "technical_profile": "kubernetes/self-managed/profiles/kubespray-v2.32.0-technical-v2.json",
            "technical_profile_blob": "6c1aa66a39803a6fb6a0a3a79b75e6df3b7ed519",
            "target": {
                "environment": "nonproduction",
                "allocation": "existing_linux_hosts",
                "control_plane_count": 1,
                "worker_count": 2,
            },
            "observations_contract": "linux.remote_preflight.technical_observations.v1",
            "coverage": "local_passive_observations_only",
        })
        play = yaml.safe_load(PLAYBOOK.read_text())
        self.assertEqual(len(play), 1)
        self.assertEqual(set(play[0]), {
            "name", "hosts", "gather_facts", "become", "strategy", "serial",
            "any_errors_fatal", "tasks",
        })
        self.assertEqual(play[0]["hosts"], "kaori_technical_pilot")
        self.assertIs(play[0]["become"], False)
        self.assertIs(play[0]["gather_facts"], False)
        self.assertEqual(play[0]["strategy"], "linear")
        self.assertEqual(play[0]["serial"], 1)
        self.assertIs(play[0]["any_errors_fatal"], True)
        tasks = play[0]["tasks"]
        self.assertEqual(len(tasks), 1)
        self.assertEqual(set(tasks[0]), {"name", "kaori_technical_observations", "timeout"})
        self.assertEqual(tasks[0]["kaori_technical_observations"], {})
        self.assertEqual(tasks[0]["timeout"], 15)

    def test_technical_operation_cannot_enter_local_smoke_manifest(self):
        with self.assertRaises(PreflightDenied):
            validate_manifest(ROOT, operation="linux.remote_preflight.technical.v2",
                              inventory=DEMO_INVENTORY, limit="kaori_technical_pilot")


class TechnicalObservationTests(unittest.TestCase):
    def test_interface_prefixes_are_canonical_not_inferred_from_address_only(self):
        m = _collector()
        wire = json.dumps([
            {"addr_info": [{"family": "inet", "local": "127.0.0.1", "prefixlen": 8}]},
            {"addr_info": [{"family": "inet", "local": "172.20.10.4", "prefixlen": 24},
                           {"family": "inet", "local": "172.20.10.5", "prefixlen": 24}]},
        ]).encode()
        result = m.normalize_interfaces(wire)
        self.assertEqual(result, {"state": "observed", "addresses": ["172.20.10.4/24", "172.20.10.5/24"]})

    def test_missing_or_invalid_interface_prefix_is_unknown(self):
        m = _collector()
        for rows in (None, [], [{"addr_info": [{"family": "inet", "local": "172.20.10.4"}]}],
                     [{"addr_info": [{"family": "inet", "local": "172.20.10.4", "prefixlen": True}]}],
                     [{"addr_info": [{"family": "inet", "local": "172.20.10.4", "prefixlen": 33}]}]):
            with self.subTest(rows=rows):
                self.assertEqual(m.normalize_interfaces(json.dumps(rows).encode()),
                                 {"state": "unknown", "addresses": []})

    def test_route_prefixes_ignore_default_only_and_preserve_other_destinations(self):
        m = _collector()
        wire = json.dumps([{"dst": "default"}, {"dst": "172.20.10.0/24"},
                           {"dst": "10.233.64.0/18"}, {"dst": "172.20.10.4"},
                           {"dst": "172.20.10.0/24"}]).encode()
        self.assertEqual(m.normalize_routes(wire), {"state": "observed", "networks": [
            "10.233.64.0/18", "172.20.10.0/24", "172.20.10.4/32"]})

    def test_unqualified_routes_never_become_an_empty_observed_set(self):
        m = _collector()
        for wire in (None, b"not json", b"[]", b'[{}]', b'[{"dst":"wrong"}]',
                     b'[{"dst":"::/0"}]', b" " * 65537):
            with self.subTest(wire_type=type(wire)):
                self.assertEqual(m.normalize_routes(wire), {"state": "unknown", "networks": []})

    def test_clock_sync_status_is_observation_only(self):
        m = _collector()
        self.assertEqual(m.normalize_clock(b"yes\n", 123456789),
                         {"state": "observed", "synchronized": True, "observed_epoch_ms": 123456789})
        self.assertEqual(m.normalize_clock(b"no\n", 123456789)["synchronized"], False)
        self.assertEqual(m.normalize_clock(None, 123456789),
                         {"state": "unknown", "synchronized": None, "observed_epoch_ms": 123456789})

    def test_command_capture_caps_output_and_timeout(self):
        m = _collector()
        self.assertEqual(m.capture((sys.executable, "-c", "print('ok')"), timeout=2), b"ok\n")
        self.assertIsNone(m.capture((sys.executable, "-c", "print('x'*70000)"), timeout=2))
        self.assertIsNone(m.capture((sys.executable, "-c", "import time; time.sleep(1)"), timeout=0.1))
        self.assertIsNone(m.capture((sys.executable, "-c", "raise SystemExit(2)"), timeout=2))


    def test_collector_never_claims_full_evidence_and_uses_only_fixed_argv(self):
        m = _collector()
        with patch.object(m, "_fixed_program", side_effect=["/usr/sbin/ip", "/usr/bin/timedatectl"]), \
                patch.object(m, "capture", side_effect=[None, None, b"yes"]) as read:
            result = m.collect()
        self.assertEqual([item.args[0] for item in read.call_args_list], [
            ("/usr/sbin/ip", "-j", "-4", "address", "show"),
            ("/usr/sbin/ip", "-j", "-4", "route", "show", "table", "all"),
            ("/usr/bin/timedatectl", "show", "--property=NTPSynchronized", "--value"),
        ])
        self.assertEqual(result["interfaces"]["state"], "unknown")
        self.assertEqual(result["routes"]["state"], "unknown")
        self.assertIs(result["clock"]["synchronized"], True)
        for key in ("full_preflight_verified", "execution_authorized", "mutation_authorized"):
            self.assertIs(result[key], False)

    def test_missing_programs_preserve_unknown_without_running_any_command(self):
        m = _collector()
        with patch.object(m, "_fixed_program", return_value=None), patch.object(m, "capture") as read:
            result = m.collect()
        read.assert_not_called()
        self.assertEqual([result[key]["state"] for key in ("interfaces", "routes", "clock")],
                         ["unknown", "unknown", "unknown"])
