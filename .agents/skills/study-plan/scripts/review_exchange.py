"""Exchange a review through private files or an explicitly chosen Python adapter."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from build_workbook import require
from review_protocol import MAX_RESPONSE_BYTES, decode_response, request
from tutor_review import apply, evidence, read_book
from tutor_server import INVALID, book_lock


def exchange(book, request_path, response_path=None):
    """The local request binds a model reply to the original evidence and schema."""
    require(book.name.endswith(".private.html") and not book.is_symlink() and book.is_file(),
            "Choose a regular .private.html workbook")
    for path in (request_path, response_path):
        if path is not None:
            require(path.name.endswith(".private.json") and not path.is_symlink(),
                    "Use private request and response files ending in .private.json")
    try:
        with book_lock(book):
            course, progress = read_book(book.read_text(encoding="utf-8-sig"))
        info = evidence(course, progress)
    except INVALID:
        raise ValueError("Open the latest saved workbook and finish a lesson before reviewing.") from None
    number = info["number"]
    lessons = course["paths"][progress["active"]]["lessons"]
    require(number is not None and not lessons[number - 1].get("tutor"),
            "Finish a new lesson before requesting a review")
    packet = dict(request(info), basis=info["basis"])
    # Two unrelated books can have interchangeable response schemas. Tie the
    # reply to this request without letting a model select the revision to edit.
    packet["instructions"] += "\nCopy the top-level requestId exactly into your JSON response."
    canonical = json.dumps(packet, sort_keys=True, allow_nan=False).encode("utf-8")
    request_id = packet["requestId"] = hashlib.sha256(canonical).hexdigest()[:24]
    shape = packet["responseSchema"]
    shape["properties"]["requestId"] = dict(type="string", enum=[request_id])
    shape["required"].append("requestId")
    # Deterministic ordering allows reformatting of workbook storage between saves.
    text = json.dumps(packet, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False) + "\n"
    if response_path is None:
        try:
            fd = os.open(request_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            raise ValueError("The request already exists. Choose a new file or add --response.") from None
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
        print("Review request saved locally. Inspect it for private details before sharing. "
              "Keep the request unchanged and save only the tutor's JSON reply in a separate .private.json file.")
        return
    require(request_path.read_text(encoding="utf-8-sig") == text,
            "The request, instructions or evidence changed. Export a fresh request and get a new reply.")
    try:
        with response_path.open("rb") as handle:
            response = decode_response(info, handle.read(MAX_RESPONSE_BYTES + 1), request_id=request_id)
        # Recheck the basis under the workbook lock, even if a browser saved meanwhile.
        apply(book, response)
    except INVALID:
        raise ValueError("Invalid or stale review. Check the response against the request schema and "
                         "export a new request if the workbook changed.") from None
    print("Tutor review saved. The connected workbook can now refresh.")


def adapter(path):
    """Only a launcher option selects code. User-supplied scripts run with local permissions."""
    script = Path(path).expanduser()
    require(script.suffix.lower() == ".py" and script.is_file() and not script.is_symlink(),
            "Select a trusted regular Python adapter ending in .py")
    script = script.resolve()

    def review(info):
        payload = json.dumps(request(info), ensure_ascii=False, allow_nan=False).encode("utf-8")
        try:
            with tempfile.TemporaryDirectory() as folder:
                result = subprocess.run(
                    [sys.executable, "-B", str(script)], input=payload, cwd=folder, shell=False,
                    stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=240,
                    env=dict(os.environ, PYTHONIOENCODING="utf-8"),
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except subprocess.TimeoutExpired:
            raise RuntimeError("The tutor adapter timed out. Your work is saved.") from None
        except (OSError, subprocess.SubprocessError):
            raise RuntimeError("Could not start the tutor adapter. Check your local setup.") from None
        if result.returncode:
            raise RuntimeError("The tutor adapter failed. Your work is saved.")
        return decode_response(info, result.stdout)

    return review


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Export a private review request or apply its JSON reply.")
    parser.add_argument("book", type=Path, help="Path to a .private.html workbook")
    parser.add_argument("--request", type=Path, required=True, help="Private request file ending in .private.json")
    parser.add_argument("--response", type=Path, help="Apply this .private.json response to the matching request")
    args = parser.parse_args()
    try:
        exchange(args.book, args.request, args.response)
    except ValueError as error:
        parser.error(str(error))
    except OSError:
        parser.error("Cannot access the workbook or review files. Check their names and permissions.")
