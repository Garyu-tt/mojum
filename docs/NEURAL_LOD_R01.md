# Synthetic population resource-budget LOD R01

Status: isolated offline compatibility contract. `mojum_compat.neural_lod`
allocates caller-defined integer resource units among explicitly supplied
`PUBLIC_SYNTHETIC` descriptors and returns a deterministic receipt.
Each descriptor receives a coarse, medium, or fine representation tier.

The V2 module preserves the exact source blob
`a5669deea7222cc88b3fdbfb11adb838c28914c3` from the latest aggregate #1529
head (`586839ed2aa4ed8139762948d82b7538613657d3`), which incorporates the
original #1519 contract. Only the package namespace changes. The receipt
schema remains `mojum.neural.population-lod/1`.

## Example

```python
from mojum_compat.neural_lod import CLASSIFICATION, plan_lod, verify_plan

descriptors = [
    {
        "population_id": "resource-a",
        "importance_milli": 800,
        "coarse_cost_units": 10,
        "medium_cost_units": 20,
        "fine_cost_units": 40,
    },
    {
        "population_id": "resource-b",
        "importance_milli": 500,
        "coarse_cost_units": 8,
        "medium_cost_units": 14,
        "fine_cost_units": 30,
    },
]

plan = plan_lod(
    descriptors,
    budget_units=36,
    classification=CLASSIFICATION,
    consent=True,
)
assert verify_plan(plan)
print([(item.population_id, item.level) for item in plan.populations])
```

## Admission and allocation

- Input uses built-in lists, dictionaries, strings, integers, and booleans. A
  boolean is not admitted for an integer field. Classification and consent are
  explicit.
- Every population ID is a unique restricted ASCII identifier with at most
  64 characters. Each row has exactly the five fields shown in the example.
- Caller-supplied costs are positive integers and strictly increase across
  tiers. Importance is a bounded nonnegative integer.
- The budget must fund the coarse baseline for every descriptor. A request
  that cannot fund the baseline raises `NeuralLODError`.
- The allocator repeatedly selects the affordable next tier with the highest
  importance-to-incremental-cost ratio. It compares ratios using integer
  cross-multiplication. Equal ratios resolve by ID and then by tier. A
  descriptor with zero importance remains coarse.
- This is a bounded deterministic greedy policy. The receipt reports that
  policy's allocation and does not establish a globally optimal allocation.

## Receipt

The frozen receipt contains the budget, baseline, used and remaining units,
upgrade count, and selected tiers, sorted by ID. Its SHA-256 checksum covers
these decision and accounting fields. `verify_plan` checks the receipt's
format, accounting relationships and checksum. The checksum is consistency
metadata. The receipt does not retain every original tier cost, so it cannot
reconstruct the complete input or independently prove policy optimality.

## Limits and scope

The bounds are 128 descriptors, 1,000,000 budget units, 100,000 cost units per
tier, and 1,000,000 importance milli-units per descriptor. There are at most
256 upgrade rounds over the bounded input. All values are caller-provided
estimates in arbitrary integer units.

The allocator has no file or network access, clock, third-party dependencies,
model execution, hardware access, physical action, or runtime integration.
It is a numeric planning receipt and makes no measurement or fidelity claim.

## Local verification

The V2 suite contains newly written ordinary numeric and public-input-domain
regressions for this compatibility contract. The original historical test
files remain in their preserved Git history. After installing a fresh Core
wheel, run the focused suite from outside the source checkout:

```sh
python -I /path/to/checkout/tests/test_neural_lod.py -v
```
