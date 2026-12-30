"""Collect first attempts from a trusted Python adapter, one process per packet.

Temporary working directories separate cases. The adapter runs with the operator's
permissions and environment and must reserve stdout for replies.
"""
import json
import os
from pathlib import Path
import random
import re
import subprocess
import sys
import tempfile
from typing import Dict


TIMEOUT = 240
MAX_BYTES = 1024 * 1024
RECEIPT = "collection.private.json"


def _new_file(path):
    return open(path, "xb", opener=lambda name, flags: os.open(name, flags, 0o600))


def _attempt(adapter, packet, destination):
    # File-backed stdin avoids blocking on a full pipe if the adapter never reads.
    # Read at most one byte past the scorer's limit, even for very large replies.
    with tempfile.TemporaryDirectory() as cwd, tempfile.TemporaryFile() as source, tempfile.TemporaryFile() as output:
        source.write(packet)
        source.seek(0)
        try:
            result = subprocess.run(
                [sys.executable, "-B", str(adapter)], cwd=cwd, stdin=source,
                stdout=output, stderr=subprocess.DEVNULL, timeout=TIMEOUT,
                env=dict(os.environ, PYTHONIOENCODING="utf-8"),
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except subprocess.TimeoutExpired:
            return "timeout"
        except OSError:
            return "error"
        if result.returncode:
            return "nonzero"
        output.seek(0)
        raw = output.read(MAX_BYTES + 1)
        with _new_file(destination) as stream:
            stream.write(raw)
        return "oversized" if len(raw) > MAX_BYTES else "returned"


def collect(directory: Path, packets: Dict[str, bytes], adapter: Path) -> dict:
    """Run all verified packets once. A receipt reserves the run even after interruption."""
    adapter = adapter.resolve()
    if adapter.suffix.lower() != ".py" or not adapter.is_file():
        raise ValueError("Supply a trusted Python adapter file ending in .py")
    if (not packets or any(not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", key)
                           or re.fullmatch(r"con|prn|aux|nul|com[0-9]|lpt[0-9]", key.lower()) for key in packets)
            or len({key.lower() for key in packets}) != len(packets)):
        raise ValueError("Expected distinct, portable case IDs")
    first = directory / "first"
    if first.is_symlink() or not first.is_dir() or any(first.iterdir()):
        raise ValueError("Collection requires an empty first directory in a fresh export")
    order = list(packets)
    random.shuffle(order)
    receipt = dict(order=order, cases=dict.fromkeys(order, "pending"))
    try:
        stream = _new_file(directory / RECEIPT)
    except FileExistsError:
        raise ValueError("This run already has a collection receipt. Use a fresh export.") from None
    with stream:
        def record():
            stream.seek(0)
            stream.write((json.dumps(receipt, indent=2) + "\n").encode("utf-8"))
            stream.truncate()
            stream.flush()

        record()
        for key in order:
            receipt["cases"][key] = _attempt(adapter, packets[key], first / (key + ".json"))
            record()
    return receipt
