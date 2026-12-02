"""Print the two-link planar kinematics reference solutions as JSON."""
import argparse
import json

from .planar_kinematics_reference import Point2, solve_both_branches


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--link1-m", type=float, default=0.7)
    parser.add_argument("--link2-m", type=float, default=0.4)
    parser.add_argument("--x-m", type=float, default=0.8)
    parser.add_argument("--y-m", type=float, default=0.5)
    args = parser.parse_args(argv)
    try:
        target = Point2(args.x_m, args.y_m)
        solutions = solve_both_branches(args.link1_m, args.link2_m, target)
    except ValueError as exc:
        parser.error(str(exc))

    report = {
        "schema": "mojum.planar-kinematics-reference/1",
        "units": {"length": "m", "angle": "rad"},
        "target_m": {"x": target.x, "y": target.y},
        "reachable": bool(solutions),
        "solutions": [
            {
                "branch": solution.branch,
                "shoulder_rad": solution.joints.shoulder,
                "elbow_rad": solution.joints.elbow,
                "achieved_m": {"x": solution.position.x, "y": solution.position.y},
                "residual_m": solution.residual_m,
            }
            for solution in solutions
        ],
    }
    print(json.dumps(report, sort_keys=True, separators=(",", ":"), allow_nan=False))


if __name__ == "__main__":
    main()
