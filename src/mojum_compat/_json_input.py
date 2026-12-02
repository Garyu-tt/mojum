"""Shared JSON decoding and depth checks for installed compatibility tools."""

import json

from mojum_core._json_nesting import exceeds_json_depth


def backend_json_text(data: bytes) -> str:
    """Use json.loads' byte encoding detection before inspecting the text."""
    return data.decode(json.detect_encoding(data), "surrogatepass")
