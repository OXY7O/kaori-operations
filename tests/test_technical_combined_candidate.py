"""Combined source candidate: one fixed read-only batch, never admitted."""

import json
import unittest
from pathlib import Path

import yaml

from automation.preflight import DEMO_INVENTORY, PreflightDenied, validate_manifest

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "automation/technical_preflight_combined_candidate.json"
PLAYBOOK = ROOT / "ansible/playbooks/linux_technical_preflight_combined.yml"


class CombinedSourceTests(unittest.TestCase):
    def test_same_attempt_collects_exact_facts_and_passive_observations(self):
        self.assertTrue(MANIFEST.is_file(), "combined manifest missing")
        manifest = json.loads(MANIFEST.read_text())
        extended = json.loads((ROOT / "automation/technical_preflight_extended_candidate.json").read_text())
        facts_manifest = json.loads((ROOT / "automation/remote_preflight_candidate.json").read_text())
        self.assertEqual(manifest, {
            **extended,
            "kind": "remote_technical_preflight_combined_source_candidate",
            "operation": "linux.remote_preflight.technical.v4",
            "playbook": "ansible/playbooks/linux_technical_preflight_combined.yml",
            "coverage": "same_attempt_facts_and_local_passive_observations_only",
            "facts_contract": facts_manifest["facts_contract"],
        })
        facts = yaml.safe_load((ROOT / facts_manifest["playbook"]).read_text())[0]
        previous = yaml.safe_load((ROOT / extended["playbook"]).read_text())[0]
        new = yaml.safe_load(PLAYBOOK.read_text())
        self.assertEqual(len(new), 1)
        self.assertEqual(set(new[0]), set(previous))
        self.assertEqual({k: v for k, v in new[0].items() if k not in ("name", "tasks")},
                         {k: v for k, v in previous.items() if k not in ("name", "tasks")})
        self.assertEqual(new[0]["tasks"], [{**facts["tasks"][0], "timeout": 15}, *previous["tasks"]])

    def test_combined_candidate_cannot_be_dispatched_by_existing_source_guard(self):
        with self.assertRaises(PreflightDenied):
            validate_manifest(ROOT, operation="linux.remote_preflight.technical.v4",
                              inventory=DEMO_INVENTORY, limit="kaori_technical_pilot")
