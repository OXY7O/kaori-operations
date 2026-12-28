from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from automation.kubespray_profile import ProfileDenied, qualify_static_profile

ROOT = Path(__file__).resolve().parents[1]
PROFILE = Path("kubernetes/self-managed/profiles/kubespray-v2.32.0-pilot.json")
TECHNICAL_PROFILE = Path("kubernetes/self-managed/profiles/kubespray-v2.32.0-technical-v2.json")


class KubesprayTechnicalProfileTests(unittest.TestCase):
    def test_exact_centos_stream_10_candidate_requires_provider_evidence(self) -> None:
        from automation.kubespray_technical_profile import qualify_technical_profile

        original = json.loads((ROOT / PROFILE).read_text(encoding="utf-8"))
        original["profile_key"] = "kubespray-self-managed-nonprod-technical-v2"
        original["pilot"]["supported_os"] = [
            {"distribution": "OracleLinux", "release": "9"},
            {"distribution": "Ubuntu", "release": "24.04"},
            {"distribution": "CentOSStream", "release": "10"},
        ]
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / TECHNICAL_PROFILE
            dest.parent.mkdir(parents=True)
            dest.write_text(json.dumps(original), encoding="utf-8")
            decision = qualify_technical_profile(Path(tmp))
            self.assertEqual(decision["status"], "requires_provider_evidence")
            self.assertEqual(decision["execution_enabled"], "false")
            self.assertEqual(decision["profile_key"], "kubespray-self-managed-nonprod-technical-v2")

    def test_technical_candidate_is_exact_and_keeps_existing_profile_narrow(self) -> None:
        from automation.kubespray_technical_profile import qualify_technical_profile

        self.assertEqual(qualify_technical_profile(ROOT)["execution_enabled"], "false")
        self.assertEqual(qualify_static_profile(ROOT)["profile_key"], "kubespray-self-managed-nonprod-pilot-v1")
        profile = json.loads((ROOT / PROFILE).read_text(encoding="utf-8"))
        self.assertEqual(profile["pilot"]["supported_os"], [
            {"distribution": "OracleLinux", "release": "9"},
            {"distribution": "Ubuntu", "release": "24.04"},
        ])

    def test_unreviewed_os_widening_and_enablement_are_denied(self) -> None:
        from automation.kubespray_technical_profile import qualify_technical_profile

        original = json.loads((ROOT / TECHNICAL_PROFILE).read_text(encoding="utf-8"))
        variants = [
            {"execution_enabled": True},
            {"mutation_authorized": True},
            {"schema_version": True},
            {"execution_enabled": 0},
            {"profile_key": "kubespray-self-managed-nonprod-pilot-v1"},
        ]
        for item in (
            {"distribution": "CentOSStream", "release": "9"},
            {"distribution": "CentOS", "release": "10"},
            {"distribution": "RedHat", "release": "10"},
            {"distribution": "CentOSStream", "release": "11"},
        ):
            variants.append({"pilot": {**original["pilot"], "supported_os": [
                *original["pilot"]["supported_os"][:2], item,
            ]}})
        for alteration in variants:
            with self.subTest(alteration=alteration), tempfile.TemporaryDirectory() as tmp:
                dest = Path(tmp) / TECHNICAL_PROFILE
                dest.parent.mkdir(parents=True)
                dest.write_text(json.dumps({**original, **alteration}), encoding="utf-8")
                with self.assertRaises(ProfileDenied):
                    qualify_technical_profile(Path(tmp))

