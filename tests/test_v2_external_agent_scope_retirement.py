"""Regression checks for the resolved external-agent automation boundary."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
RETIRED_MODULES = (
    "agent_heartbeat",
    "agent_key_lifecycle",
    "external_agent_ingress_limit",
)
RETAINED_SECURITY_MODULES = (
    "fencing",
    "mesh_contract",
    "nats_delivery_contract",
)


class ExternalAgentScopeRetirementTests(unittest.TestCase):
    def test_retired_modules_are_absent_from_source_and_installed_core(self):
        source = ROOT / "src" / "mojum_compat"
        for module in RETIRED_MODULES:
            with self.subTest(module=module):
                self.assertFalse((source / f"{module}.py").exists())
                self.assertIsNone(importlib.util.find_spec(f"mojum_compat.{module}"))

    def test_active_product_docs_and_workflow_have_no_retired_references(self):
        checked = (
            ROOT / "README.md",
            ROOT / ".github" / "workflows" / "v2-installed-package.yml",
        )
        for path in checked:
            text = path.read_text(encoding="utf-8")
            for module in RETIRED_MODULES:
                with self.subTest(path=path.name, module=module):
                    self.assertNotIn(module, text)

    def test_retained_product_security_contracts_remain_installed(self):
        for module in RETAINED_SECURITY_MODULES:
            with self.subTest(module=module):
                self.assertIsNotNone(importlib.util.find_spec(f"mojum_compat.{module}"))


if __name__ == "__main__":
    unittest.main()
