# Installed VRM pose projector R0.1

The Core wheel carries the frozen V1 `vrm_pose_projector.mjs` module as a
visualization boundary. Export it to a new local file before importing it into
an application that already loaded a VRM avatar and `three-vrm`:

```sh
mojum-vrm-projector-export --output ./vrm_pose_projector.mjs
```

The command refuses overwrite and prints a receipt containing the frozen
baseline, byte count and SHA-256. It performs no network request and does not
load a renderer, avatar, animation library or simulation.

The JavaScript API accepts an already loaded VRM humanoid plus explicit
joint-to-bone-axis bindings. Every measured pose packet must use
`mojum.vrm-measured-pose/1`, contain exactly the bound joints, carry finite
angles within `[-pi, pi]`, and advance both tick and simulated time. All input
is validated before visual rotations change. A renderer assignment failure
restores the prior rotations. `resetReplay()` restores the captured avatar
pose and resets only the visualization stream.

This module provides a read-only visual projection. It does not authenticate
pose packets, mutate the organism, control actuators, download a VRM, or prove
physical correspondence between a virtual joint and an avatar bone.
