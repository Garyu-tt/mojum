# Mojum Aquarium

Aquarium is the offline habitat package for Mojum V2. It includes the habitat
runtime, SQLite journal inspection and backup commands, and standalone HTML
tools for editing room drafts and viewing exported traces. Version 2.0.0a0 is a
prerelease cutover candidate. It requires the
matching `mojum-core==2.0.0a0` and `mojum-genesis-ledger==0.1.0` packages.
The package is tested with Python 3.11, 3.12, and 3.13.

## Installation

Use the [V2 build artifacts](https://github.com/Garyu-tt/mojum/actions?query=branch%3Aintegration%2Fv2-cutover)
to obtain the tested offline wheelhouse for an accepted integration commit.
Follow the [offline wheelhouse installation guide](https://github.com/Garyu-tt/mojum/blob/integration/v2-cutover/README.md#run-the-v2-aquarium-habitat)
to verify the artifact and install Core, Aquarium, and the pinned GENESIS
provider from the hash-locked requirements in a fresh virtual environment.

The [V2 source installation guide](https://github.com/Garyu-tt/mojum/blob/integration/v2-cutover/README.md#build-and-install-from-source)
describes building the Aquarium and Core wheels from their verified source
archives. The GENESIS provider is distributed separately. Run the complete
integration test suites from the repository checkout with the pinned provider.

Aquarium is licensed under GPL-3.0-or-later. See the included `LICENSE` file.
