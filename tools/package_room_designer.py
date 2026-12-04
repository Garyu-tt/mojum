"""Assemble the repository's room designer sources into standalone UTF-8 HTML."""

import argparse
import hashlib
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import sys
import tempfile


TOOLS = Path(__file__).resolve().parent
TEMPLATE = TOOLS / "room_designer.html"
SCRIPTS = (
    "room_designer_core.js",
    "room_designer_history.js",
    "room_walk_preview.js",
)
SCRIPT_GLOBALS = (
    "MojumRoomDesignerCore",
    "MojumRoomHistory",
    "MojumWalkPreview",
)
PACKAGED_HTML = TOOLS.parent / "plugins/aquarium/src/mojum_aquarium/data/room_designer.html"
MAX_SOURCE_BYTES = 1_048_576
MAX_OUTPUT_BYTES = 2 * MAX_SOURCE_BYTES


class _ScriptSrcScanner(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []

    def handle_starttag(self, tag, attrs):
        if tag == "script" and any(name == "src" for name, _ in attrs):
            self.tags.append(self.get_starttag_text())

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)


def _external_script_tags(html):
    scanner = _ScriptSrcScanner()
    scanner.feed(html)
    scanner.close()
    return scanner.tags


def _read_small_source(path):
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError("Room designer source must be a regular nonsymlink file")
    with path.open("rb") as source:
        data = source.read(MAX_SOURCE_BYTES + 1)
    if not data or len(data) > MAX_SOURCE_BYTES:
        raise ValueError("Room designer source size outside 1 MiB budget")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as error:
        raise ValueError("Room designer source is not UTF-8") from error
    return text.replace("\r\n", "\n").replace("\r", "\n")


def build_html(*, template_path=TEMPLATE, script_paths=None) -> bytes:
    html = _read_small_source(template_path)
    if script_paths is None:
        script_paths = tuple(TOOLS / script for script in SCRIPTS)
    else:
        script_paths = tuple(map(Path, script_paths))
    if len(script_paths) != len(SCRIPTS):
        raise ValueError("Expected exactly three room designer script sources")

    for script in SCRIPTS:
        marker = f'<script src="./{script}"></script>'
        if html.count(marker) != 1:
            raise ValueError(f"Expected exactly one {script} tag in the room designer template")

    expected_tags = [f'<script src="./{script}">' for script in SCRIPTS]
    if sorted(_external_script_tags(html)) != sorted(expected_tags):
        raise ValueError("Unexpected external room designer script dependency")

    for script, global_name, source_path in zip(SCRIPTS, SCRIPT_GLOBALS, script_paths):
        marker = f'<script src="./{script}"></script>'
        source = _read_small_source(source_path)
        if "</script" in source.lower() or "<!--" in source:
            raise ValueError("Room designer script contains an unsafe HTML delimiter")
        if global_name not in source:
            raise ValueError(f"Wrong room designer source for {script}")
        html = html.replace(marker, f"<script>\n{source}</script>", 1)
    if _external_script_tags(html):
        raise ValueError("Standalone room designer still requires an external script")
    rendered = html.encode("utf-8")
    if len(rendered) > MAX_OUTPUT_BYTES:
        raise ValueError("Standalone room designer exceeds the 2 MiB output budget")
    return rendered


def write_standalone(destination):
    """Publish the generated HTML to a new file and return its receipt."""
    path = Path(destination)
    if path.suffix.lower() != ".html" or path.name in (".", ".."):
        raise ValueError("Room designer output must have an .html extension")
    if path.is_symlink() or path.exists():
        raise ValueError("Room designer output already exists; refusing to overwrite")
    parent = path.parent
    if parent.is_symlink() or not parent.is_dir():
        raise ValueError("Room designer output requires an existing nonsymlink directory")

    html = build_html()
    fd = None
    staged_path = None
    try:
        fd, name = tempfile.mkstemp(prefix=".mojum-room-", suffix=".part", dir=parent)
        staged_path = Path(name)
        with os.fdopen(fd, "wb") as staged:
            fd = None
            staged.write(html)
            staged.flush()
            os.fsync(staged.fileno())
        # Publish only after the file is complete, without replacing an existing file.
        try:
            os.link(staged_path, path)
        except FileExistsError as error:
            raise ValueError(
                "Room designer output appeared concurrently; refusing to overwrite"
            ) from error
        if hasattr(os, "O_DIRECTORY"):
            directory_fd = os.open(parent, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
    finally:
        if fd is not None:
            os.close(fd)
        if staged_path is not None:
            staged_path.unlink(missing_ok=True)

    return {
        "status": "NEW_STANDALONE_OFFLINE_ROOM_DESIGNER_WRITTEN",
        "bytes": len(html),
        "sha256": hashlib.sha256(html).hexdigest(),
        "file": str(path),
        "privacy": "local_file_only_no_journal_created",
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true",
                      help="compare generated bytes with the packaged HTML")
    mode.add_argument("--out", type=Path,
                      help="publish generated HTML to a new file and print a JSON receipt")
    args = parser.parse_args(argv)
    try:
        if args.out is not None:
            print(json.dumps(write_standalone(args.out)))
        elif args.check:
            html = build_html()
            if html != PACKAGED_HTML.read_bytes():
                print("Room designer sources differ from the packaged HTML", file=sys.stderr)
                return 1
            print("Room designer sources match the packaged HTML", file=sys.stderr)
        else:
            sys.stdout.buffer.write(build_html())
    except (OSError, ValueError) as error:
        parser.exit(2, f"Room designer build failed: {error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
