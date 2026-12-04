# External-agent security scope resolution for Mojum V2 (#1804)

The accepted product-scope catalog held three generic compatibility modules
until a named product consumer could be identified. The review found no active
runtime import, console command, package dependency or product workflow
consumer for any of them.

Their provenance is issue #717, whose acceptance boundary is the Cezar
developer dashboard and authenticated lifecycle reconciliation for ChatGPT
automations, CPU Legion workers and native Cezar jobs. Issues #1240 and #1303
are additive offline slices of that same external developer-agent boundary.
The README examples and installed-package jobs exercised the modules directly
and did not establish another consumer.

The following active V2 modules and their direct tests are therefore retired:

- `mojum_compat.agent_heartbeat`
- `mojum_compat.agent_key_lifecycle`
- `mojum_compat.external_agent_ingress_limit`

Frozen Git history remains the source of the retired contracts. Product
security remains represented by the retained mesh fencing, placement, NATS
delivery and model diagnostics contracts. Noosphere keeps its separate product
key lifecycle implementation. Ordinary CI and independent acceptance remain
unchanged.

`tests/test_v2_external_agent_scope_retirement.py` checks both the source tree
and an installed Core wheel. It rejects reintroduced modules or active product
documentation and workflow references while proving that retained mesh
security modules remain importable.

The canonical installed product-scope smoke also includes these three modules,
so the Core wheel and the installed Aquarium launcher reject all fourteen
retired development-automation modules on every platform path that executes
the shared audit. The product-scope catalog test requires exact coverage of
every retired Python source path.
