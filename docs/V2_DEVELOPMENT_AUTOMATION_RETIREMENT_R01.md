# Mojum V2 development-automation retirement R0.1

Issue #1804 corrects the V2 product boundary. Spartan and local developer-agent
orchestration remain available in frozen V1 history and are intentionally
excluded from the installable Mojum V2 product.

## Initial retirement in PR #1806

| Surface | Active V2 paths | Disposition |
| --- | --- | --- |
| Spartan in-flight telemetry audit | `src/mojum_compat/spartan_inflight_audit.py`, `tests/test_spartan_inflight_audit.py`, `integration_tests/installed_spartan_inflight_audit_smoke.py` | Remove the module, installed command, tests and platform smoke. It measures developer-model calls and has no product-runtime consumer. |
| Installed command and documentation | `pyproject.toml`, `README.md` | Remove `mojum-spartan-inflight-audit` and its operator section. |
| Package and wheelhouse coverage | `.github/workflows/v2-installed-package.yml`, `integration_tests/installed_aquarium_launcher_smoke.py` | Remove obsolete execution and replace it with a regression that rejects restored Spartan source or entry points. |
| Retired restoration candidates | PR #1802 and PR #1803 | Closed unmerged after scope verification. Both extend retired developer-agent accounting or patch intake. |
| External-agent heartbeat and ingress policy | `src/mojum_compat/agent_heartbeat.py`, `src/mojum_compat/agent_key_lifecycle.py`, `src/mojum_compat/external_agent_ingress_limit.py`, matching tests, README examples and installed-package invocations | Remove after the named-consumer review found only Cezar developer-agent lifecycle provenance under #717 and no product-runtime import or consumer. |

The frozen V1 source and the generated cutover inventories are retained as
historical evidence. The archived Spartan tests are intentionally out of V2
scope under #1804. Their absence is a product decision rather than missing test
coverage.

## Additional retirement in PR #1807 and mixed-use review

| Surface | V2 paths at the initial retirement | Current disposition |
| --- | --- | --- |
| Local QA scheduler | `src/mojum_compat/qa_lifecycle.py`, `src/mojum_compat/qa_runnable_selection.py`, `src/mojum_compat/qa_work_queue.py`, matching `tests/test_qa_*.py`, and README examples | Retired by PR #1807 as local developer QA supervision. |
| PR queue triage | `src/mojum_compat/pr_queue_triage.py`, `tests/test_pr_queue_triage.py`, `pyproject.toml`, README and installed-package coverage | Retired by PR #1807 as local developer dispatch tooling. |
| GPU fanout | `src/mojum_compat/gpu_legion_fanout.py`, `tests/test_gpu_legion_fanout.py`, `integration_tests/installed_gpu_fanout_smoke.py`, `docs/GPU_LEGION_FANOUT_R01.md`, `pyproject.toml`, README and installed-package coverage | Retired by PR #1807 as developer-agent fanout. Separate product GPU placement, artifact integrity and loopback diagnostics remain in scope. |
| Heartbeat and ingress policies | `src/mojum_compat/agent_heartbeat.py`, `src/mojum_compat/agent_key_lifecycle.py`, `src/mojum_compat/external_agent_ingress_limit.py` and matching tests/docs | Retired by PR #1811 after the named-consumer review found no active Mojum product-runtime consumer. |

PR #1807 additionally retires local CI evidence and PR-snapshot evaluators,
multihost planning for developer-agent admission, and the packaged developer
merge evaluator. Its [detailed inventory](cutover-inventory/P0_DEVELOPMENT_AUTOMATION_RETIREMENT_20261203.md)
records exact files, retired tests and remaining mixed-use review.

## Retained product and release surfaces

- Hosted independent-review evidence and ordinary CI remain active because
  #1804 requires branch protections and exact-head acceptance.
- CPU capacity, GPU placement, GGUF verification and the loopback model canary
  are retained product runtime under the accepted [scope catalog](cutover-inventory/v2-product-scope-catalog-20261203.json)
  (#1809). They support local product model execution without requiring
  developer-agent orchestration.
- The [optional integration scope correction](cutover-inventory/P0_OPTIONAL_INTEGRATION_SCOPE_20261203.md)
  (#1810) removes the three developer-only catalog entries and retains the
  eleven product entries in schema `mojum.optional-integrations/2`.
- Core, GENESIS, Aquarium, Noosphere, model, sensor and organism runtime paths
  are unchanged by this revision.

## Acceptance evidence

`tests/test_v2_scope_retirement.py` inspects installed-command metadata and
the active source tree. It fails if a Spartan module or command returns, or if
the active product documentation and installed-platform paths regain Spartan
references. Frozen V1 and cutover inventory references are outside that guard
so historical evidence stays intact. The broader installed-package guard in
`integration_tests/installed_product_scope_smoke.py` checks all eleven modules
and five console commands retired by PR #1807, including launcher absence.
