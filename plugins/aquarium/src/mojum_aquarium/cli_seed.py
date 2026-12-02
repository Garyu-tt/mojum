"""Read the bounded, canonical seed configuration used by Aquarium CLIs."""

import json
import os
import stat

from mojum.genesis import validate_seed
from mojum_core._json_nesting import MAX_JSON_DEPTH, exceeds_json_depth


MAX_SEED_BYTES = 64 * 1024


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("genome JSON contains a duplicate key")
        result[key] = value
    return result


def _reject_constant(_value):
    raise ValueError("genome JSON requires finite canonical numbers")


def load_seed_file(path, *, max_bytes=MAX_SEED_BYTES):
    """Admit a normal UTF-8 seed using the caller's established byte limit."""
    limit_error = f"genome exceeds the {max_bytes // 1024} KiB input limit"

    def opener(filename, flags):
        return os.open(filename, flags | getattr(os, "O_NONBLOCK", 0))

    if isinstance(path, (str, bytes, os.PathLike)):
        with open(path, "rb", opener=opener) as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode):
                raise ValueError("genome must be a regular file")
            if info.st_size > max_bytes:
                raise ValueError(limit_error)
            payload = stream.read(max_bytes + 1)
    else:
        # A packaged Traversable may be backed by a ZIP rather than a path.
        with path.open("rb") as stream:
            payload = stream.read(max_bytes + 1)
    if len(payload) > max_bytes:
        raise ValueError(limit_error)
    raw = payload.decode("utf-8")
    if exceeds_json_depth(raw, MAX_JSON_DEPTH):
        raise ValueError("genome JSON nesting depth exceeded")
    return validate_seed(json.loads(
        raw, object_pairs_hook=_unique_object, parse_constant=_reject_constant,
    ))
