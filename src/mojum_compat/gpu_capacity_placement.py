"""Exact offline GPU capacity arithmetic for a declared synthetic inventory."""

from functools import lru_cache
import itertools


class InventoryError(ValueError):
    """The declared capacity inputs are outside the exact planner contract."""


def exact_placement(free_mib_by_index, *, model_mib, reserve_mib, max_gpus, max_replicas):
    """Return disjoint groups of device indices, without inspecting any hardware.

    Pass a plain dict of integer device indices to free MiB (up to 12 devices).
    A result is advisory arithmetic only, not hardware compatibility evidence.
    An empty tuple means the declared budget fits no groups.
    """
    for name, value, lower, upper in (
        ("model_mib", model_mib, 4096, 262144),
        ("reserve_mib", reserve_mib, 256, 16384),
        ("max_gpus", max_gpus, 1, 4),
        ("max_replicas", max_replicas, 1, 32),
    ):
        if type(value) is not int or not lower <= value <= upper:
            raise InventoryError(f"{name} must be an integer in [{lower}, {upper}]")
    if type(free_mib_by_index) is not dict or len(free_mib_by_index) > 12:
        raise InventoryError("exact placement requires a dict of at most 12 GPUs")
    devices = {}
    for index, free in free_mib_by_index.items():
        if type(index) is not int or not 0 <= index <= 255:
            raise InventoryError("GPU index must be an integer in [0, 255]")
        if type(free) is not int or not 0 <= free <= 2**20:
            raise InventoryError("free MiB must be an integer in [0, 1048576]")
        devices[index] = {"free_mib": free}
    return _optimal_placement(devices, model_mib, reserve_mib, max_gpus, max_replicas)


def _optimal_placement(devices, model_mib, reserve_mib, max_gpus, max_replicas=32):
    """Exact, deterministic maximum-replica set packing for at most 12 GPUs.

    The old smallest-cardinality-first greedy selection can strand small
    devices: 9+9 GiB occupies both large GPUs, although 9+3+3 twice fits.
    Cache by used-device mask and remaining replica budget. Optimize the
    requested plan directly: truncating a larger optimum can waste cards.
    """
    indices = sorted(devices)
    if len(indices) > 12:
        raise InventoryError("exact placement accepts at most 12 GPUs")
    usable = {i: max(0, devices[i]["free_mib"] - reserve_mib) for i in indices}
    n = len(indices)

    def score(groups):
        return (
            -len(groups),
            sum(len(group) for group in groups),
            sum(sum(usable[i] for i in group) - model_mib for group in groups),
            groups,
        )

    @lru_cache(maxsize=None)
    def search(mask, remaining_replicas):
        if remaining_replicas == 0:
            return ()
        first = next((i for i in range(n) if not mask & (1 << i)), None)
        if first is None:
            return ()
        best = search(mask | (1 << first), remaining_replicas)
        remaining = [i for i in range(first + 1, n) if not mask & (1 << i)]
        for count in range(1, min(max_gpus, len(remaining) + 1) + 1):
            for tail in itertools.combinations(remaining, count - 1):
                positions = (first,) + tail
                candidate_group = tuple(indices[i] for i in positions)
                if sum(usable[i] for i in candidate_group) < model_mib:
                    continue
                group_mask = sum(1 << i for i in positions)
                candidate = (candidate_group,) + search(mask | group_mask,
                                                        remaining_replicas - 1)
                if score(candidate) < score(best):
                    best = candidate
        return best

    return search(0, min(max_replicas, n))
