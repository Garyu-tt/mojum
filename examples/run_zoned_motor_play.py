"""Drive the installed zone-local policy from measured point-room outcomes."""

import json

from mojum_aquarium.developmental_escape import ZonedEscapePlay
from mojum_compat.world_room import Room, advance, initial_state


def main():
    room = Room(1, 1, ((0.375, 0.375, 0.25, 0.25),))
    state = initial_state(room, 0.125, 0.125)
    policy = ZonedEscapePlay()
    positions = {(state.x, state.y)}
    blocked = longest_rest = 0
    for tick in range(400):
        position = (state.x, state.y)
        intent = policy.choose(tick, position)
        state, outcome = advance(
            room, state, tick=tick + 1, dx=intent["dx"], dy=intent["dy"],
            expected_revision=state.revision,
        )
        result = policy.observe(tick=tick, position=position, kind=intent["kind"],
                                blocked=outcome["blocked"])
        blocked += outcome["blocked"]
        positions.add((state.x, state.y))
        longest_rest = max(longest_rest, policy.rest_streak)
    print(json.dumps({
        "ticks": state.tick, "distinct_positions": len(positions),
        "blocked_moves": blocked, "longest_rest_streak": longest_rest,
        "model_sha256": result["model_sha256"], "room_revision": state.revision,
    }, sort_keys=True))


if __name__ == "__main__":
    main()
