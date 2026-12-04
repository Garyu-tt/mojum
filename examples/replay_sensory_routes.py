"""Route a synthetic contact and resume pending deliveries from a queue snapshot."""

from mojum_compat import spinal_conduction as conduction
from mojum_compat import spinal_sensory_map as sensory


def main():
    public = {"visibility": "PUBLIC_SYNTHETIC", "consent": "explicit"}
    surface = sensory.compile_sensory_map({
        **public, "schema": sensory.MAP_SCHEMA, "map_id": "surface", "revision": 1,
        "regions": [{"region_id": "arm.left", "pathway": "spinal",
                     "routes": ["C5", "C6"], "density_ppm": 250_000, "lod": 2}],
    })
    receipt = sensory.route_contact(surface, {
        **public, "schema": sensory.CONTACT_SCHEMA, "map_id": surface.map_id,
        "map_revision": surface.revision, "region_id": "arm.left", "tick": 1,
        "event_id": "touch-1", "source_id": "fixture", "source_revision": 1,
        "signal_ppm": 125_000,
    })
    profile = conduction.compile_conduction_profile({
        **public, "schema": conduction.PROFILE_SCHEMA, "revision": 1,
        "routes": [{"route_id": "C5", "delay_ticks": 1},
                   {"route_id": "C6", "delay_ticks": 3}], "max_pending": 2,
    })
    queue = conduction.SpinalConductionQueue(profile)
    signals = [{
        **public, "schema": conduction.SIGNAL_SCHEMA, "profile_revision": profile.revision,
        "route_id": route, "event_id": f"{receipt.event_id}.{route}",
        "source_id": receipt.source_id, "source_revision": receipt.source_revision,
        "signal_milli": receipt.signal_ppm // 1000,
    } for route in receipt.routes]
    queue.step(receipt.tick, signals)
    resumed = conduction.SpinalConductionQueue.from_snapshot(profile, queue.snapshot())
    deliveries = []
    for tick in range(2, 5):
        frame = resumed.step(tick, [])
        assert frame == queue.step(tick, [])
        deliveries.extend((item.route_id, item.delivered_tick) for item in frame.deliveries)
    assert deliveries == [("C5", 2), ("C6", 4)]
    print(deliveries)


if __name__ == "__main__":
    main()
