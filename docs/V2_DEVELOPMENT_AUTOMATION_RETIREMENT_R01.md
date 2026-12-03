# Mojum V2 development-automation retirement R0.1

Issue #1804 corrects the V2 product boundary. Spartan and local developer-agent
orchestration remain available in frozen V1 history and are intentionally
excluded from the installable Mojum V2 product.

## Removed in this revision

| Surface | Active V2 paths | Disposition |
| --- | --- | --- |
| Spartan in-flight telemetry audit | `src/mojum_compat/spartan_inflight_audit.py`, `tests/test_spartan_inflight_audit.py`, `integration_tests/installed_spartan_inflight_audit_smoke.py` | Remove the module, installed command, tests and platform smoke. It measures developer-model calls and has no product-runtime consumer. |
| Installed command and documentation | `pyproject.toml`, `README.md` | Remove `mojum-spartan-inflight-audit` and its operator section. |
| Package and wheelhouse coverage | `.github/workflows/v2-installed-package.yml`, `integration_tests/installed_aquarium_launcher_smoke.py` | Remove obsolete execution and replace it with a regression that rejects restored Spartan source or entry points. |
| Open restoration candidates | PR #1802 and PR #1803 | Do not merge. Both extend retired developer-agent accounting or patch intake. |
| External-agent heartbeat and ingress policy | `src/mojum_compat/agent_heartbeat.py`, `src/mojum_compat/agent_key_lifecycle.py`, `src/mojum_compat/external_agent_ingress_limit.py`, matching tests, README examples and installed-package invocations | Remove after the named-consumer review found only Cezar developer-agent lifecycle provenance under #717 and no product-runtime import or consumer. |

The frozen V1 source and the generated cutover inventories are retained as
historical evidence. The archived Spartan tests are intentionally out of V2
scope under #1804. Their absence is a product decision rather than missing test
coverage.

## Mixed-use inventory requiring separate review

| Surface | Exact active V2 paths | Current disposition |
| --- | --- | --- |
| Local QA scheduler | `src/mojum_compat/qa_lifecycle.py`, `src/mojum_compat/qa_runnable_selection.py`, `src/mojum_compat/qa_work_queue.py`, matching `tests/test_qa_*.py`, and README examples | Candidate for a later cleanup. These modules describe a local developer QA supervisor, but this revision avoids combining unrelated accepted history with the first Spartan removal. |
| PR queue triage | `src/mojum_compat/pr_queue_triage.py`, `tests/test_pr_queue_triage.py`, `pyproject.toml`, README and installed-package coverage | Candidate for a later cleanup after required release evidence paths are separated from developer dispatch. |
| GPU fanout | `src/mojum_compat/gpu_legion_fanout.py`, `tests/test_gpu_legion_fanout.py`, `integration_tests/installed_gpu_fanout_smoke.py`, `docs/GPU_LEGION_FANOUT_R01.md`, `pyproject.toml`, README and installed-package coverage | Candidate for a later cleanup. Its current task schema is Spartan-agent-specific, while the loopback transport may contain reusable product-runtime mechanics. |

## Retained product and release surfaces

- `mojum_core.merge_gate`, independent-review evidence and ordinary CI remain
  active because #1804 requires branch protections and exact-head acceptance.
- CPU capacity, GPU placement, GGUF verification and the loopback model canary
  remain active pending mixed-use review. They support local product model
  execution without requiring developer-agent orchestration.
- Core, GENESIS, Aquarium, Noosphere, model, sensor and organism runtime paths
  are unchanged by this revision.

## Acceptance evidence

`tests/test_v2_scope_retirement.py` inspects installed-command metadata and
the active source tree. It fails if a Spartan module or command returns, or if
the active product documentation and installed-platform paths regain Spartan
references. Frozen V1 and cutover inventory references are outside that guard
so historical evidence stays intact.
