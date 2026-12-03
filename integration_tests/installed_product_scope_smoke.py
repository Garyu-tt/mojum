"""Check that retired V2 development tooling is absent from the installed wheel."""

from importlib.metadata import distribution
from importlib.util import find_spec
import os
from pathlib import Path
import sysconfig


RETIRED_MODULES = (
    "mojum_core.merge_gate",
    "mojum_compat.agent_heartbeat",
    "mojum_compat.agent_key_lifecycle",
    "mojum_compat.cpu_legion_multihost_capacity",
    "mojum_compat.external_agent_ingress_limit",
    "mojum_compat.gpu_legion_fanout",
    "mojum_compat.independent_review_gate",
    "mojum_compat.pr_queue_triage",
    "mojum_compat.qa_ci_evidence",
    "mojum_compat.qa_lifecycle",
    "mojum_compat.qa_pr_snapshot",
    "mojum_compat.qa_runnable_selection",
    "mojum_compat.qa_work_queue",
    "mojum_compat.spartan_inflight_audit",
)
RETIRED_SCRIPTS = (
    "mojum-gpu-fanout",
    "mojum-merge-gate",
    "mojum-multihost-capacity",
    "mojum-pr-queue-triage",
    "mojum-spartan-inflight-audit",
)


def main():
    wheel = distribution("mojum-core")
    entries = {entry.name for entry in wheel.entry_points if entry.group == "console_scripts"}
    for module in RETIRED_MODULES:
        assert find_spec(module) is None, f"Installed retired module: {module}"
    scripts = Path(sysconfig.get_path("scripts"))
    for name in RETIRED_SCRIPTS:
        assert name not in entries, f"Installed retired entry point: {name}"
        for suffix in ("", ".exe", "-script.py"):
            path = scripts / (name + suffix)
            assert not path.exists(), f"Installed retired launcher: {path.name}"
    print(f"INSTALLED_CORE_PRODUCT_SCOPE_OK os={os.name} "
          f"retired_modules={len(RETIRED_MODULES)} retired_scripts={len(RETIRED_SCRIPTS)}")


if __name__ == "__main__":
    main()
