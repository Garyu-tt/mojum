# Optional integration scope correction for Mojum V2 (#1804)

The V2 optional integration catalog is a packaged, read-only list of planned
upstreams. It imports and installs none of them. Owner issue #1804 removes
Spartan and local development-agent orchestration from the Mojum product
boundary. Three catalog entries served only that retired boundary.

| Removed key | Issue | Exact retired purpose |
| --- | ---: | --- |
| `fleet` | #696 | llama.cpp and LiteLLM provider admission for Spartan 300, including developer-worker leases and generated-test isolation |
| `eval` | #697 | Langfuse tracing of patch, test, pull-request and independent developer-QA outcomes under Cezar |
| `schedule` | #701 | Ray and Temporal execution delegated behind Cezar and Spartan for developer-work retries and pull-request publication |

The issue bodies were reviewed individually before removal. Their frozen Git
history remains available. Removing these static entries does not uninstall a
package or remove a runtime dependency because Core has no mandatory
dependencies and the catalog never imports its candidate packages.

Schema `mojum.optional-integrations/2` is the exact eleven-issue product map.
It retains #689–#695, #698–#700 and #702. In particular, `multi`/#698 remains
because its NATS JetStream and cr-sqlite candidates serve the Mojum Mesh and
Noosphere product boundary. Physics, model, memory, backup, speech, avatar,
graph UI, education and kinematics entries also remain opt-in and disabled by
default.

The validator rejects schema `/1`, any missing product issue, any additional
issue and reintroduction of #696, #697 or #701. Unit coverage and the installed
offline console smoke verify the same eleven-entry receipt without importing,
installing or contacting an optional upstream.

The installed-package workflow pins the same eleven-entry count after running
the unit suite and console launcher from the built wheel.
