# Mojum Core

Mojum Core provides the V2 graph execution interfaces and legacy compatibility
utilities as a standalone Python package. Version 2.0.0a0 is a prerelease
cutover candidate. The Core wheel has no third-party runtime dependencies.

The V2 integration branch maintains the current installation instructions and
cross-package integration tests. The package is tested with Python 3.11, 3.12,
and 3.13.

## Installation

Use the [V2 build artifacts](https://github.com/Garyu-tt/mojum/actions?query=branch%3Aintegration%2Fv2-cutover)
to obtain the tested offline wheelhouse for an accepted integration commit.
It includes Core, Aquarium, the pinned GENESIS provider, and their verification
files. Follow the [offline wheelhouse installation guide](https://github.com/Garyu-tt/mojum/blob/integration/v2-cutover/README.md#run-the-v2-aquarium-habitat)
to verify the artifact and install from the hash-locked requirements in a fresh
virtual environment.

For source archives and wheel builds, see the
[V2 source installation guide](https://github.com/Garyu-tt/mojum/blob/integration/v2-cutover/README.md#build-and-install-from-source).
The Core source distribution contains the inputs required to build its wheel.
Run the complete integration test suites from the repository checkout.

Mojum Core is licensed under GPL-3.0-or-later. See the included `LICENSE` file.
