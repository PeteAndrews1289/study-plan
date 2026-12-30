"""A one-click, read-only Codex review for a private, locally launched book.

No browser-supplied prompts, flags or file paths. Only the server applies an
answer, after validating the model output against the latest saved evidence.
"""
import json
import os
from pathlib import Path
import subprocess
import tempfile

# Keep the v0.2 imports available for existing callers.
from review_protocol import MAX_RESPONSE_BYTES, decode_response, instructions, normalize, request, schema


HIDDEN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
# Leave space under CreateProcessW's 32,767 UTF-16 units for the npm launcher.
MAX_COMMAND_UNITS = 32000


def path_folders():
    # Look only in absolute PATH entries. Do not search the workbook folder.
    for entry in os.environ.get("PATH", "").split(os.pathsep):
        folder = Path(entry.strip('"'))
        if folder.is_absolute() and folder.resolve() != Path.cwd().resolve():
            yield folder


def find_program(name):
    for folder in path_folders():
        candidate = folder / name
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate)
    return None


def npm_windows_command():
    # npm puts a .cmd shim on PATH. Invoke the package entry point via Node
    # directly so neither the instructions nor any evidence reaches cmd.exe.
    node = find_program("node.exe")
    if node:
        for folder in path_folders():
            script = folder / "node_modules/@openai/codex/bin/codex.js"
            if (folder / "codex.cmd").is_file() and script.is_file():
                return (node, str(script))
    return None


def locate_codex():
    native = find_program("codex.exe" if os.name == "nt" else "codex")
    if native:
        return native
    if os.name == "nt":
        npm = npm_windows_command()
        if npm:
            return npm
        # A launcher opened from Explorer may lack the desktop application's PATH.
        ps = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32/WindowsPowerShell/v1.0/powershell.exe"
        try:
            out = subprocess.run([str(ps), "-NoProfile", "-NonInteractive", "-Command",
                                  "(Get-AppxPackage -Name OpenAI.Codex | Select-Object -First 1).InstallLocation"],
                                 text=True, capture_output=True, timeout=12, creationflags=HIDDEN)
            install = Path(out.stdout.strip())
            exe = install / "app/resources/codex.exe"
            if install.is_absolute() and exe.is_file():
                return str(exe)
        except (OSError, ValueError, subprocess.SubprocessError):
            pass
    return None


def generate(exe, info):
    if not exe:
        raise RuntimeError("Codex CLI is unavailable. Check the installation and reopen this workbook.")
    packet = request(info)
    payload = json.dumps(packet["evidence"], ensure_ascii=False, allow_nan=False).encode("utf-8")
    if len(payload) > 320000:
        raise RuntimeError("This history is too long for the button. Ask for a review in your study chat.")
    env = os.environ.copy()
    for key in ("CODEX_API_KEY", "OPENAI_API_KEY", "CODEX_ACCESS_TOKEN", "CODEX_THREAD_ID"):
        env.pop(key, None)
    with tempfile.TemporaryDirectory(prefix="study-review-") as tmp:
        folder = Path(tmp)
        output = folder / "review.json"
        shape = folder / "shape.json"
        shape.write_text(json.dumps(packet["responseSchema"]), encoding="utf-8")
        executable = list(exe) if isinstance(exe, tuple) else [exe]
        command = executable + ["-a", "never", "exec", "--ephemeral", "--skip-git-repo-check",
                   "--sandbox", "read-only", "--ignore-user-config", "--no-read-memories",
                   "--no-subagents", "--web-search", "disabled"]
        for flag in ("apps", "plugins", "hooks", "shell_tool", "unified_exec", "computer_use", "multi_agent_v2"):
            command.extend(["--disable", flag])
        command.extend(["--output-schema", str(shape), "--output-last-message", str(output), packet["instructions"]])
        # Count the complete quoted Windows command, including paths and flags.
        # For long guides, reproduce the CLI's separate stdin block in one pipe.
        # Escaping '<' prevents an evidence string from closing the block.
        if len(subprocess.list2cmdline(command).encode("utf-16-le")) // 2 > MAX_COMMAND_UNITS:
            command[-1] = "-"
            payload = (packet["instructions"].encode("utf-8") + b"\n\n<stdin>\n"
                       + payload.replace(b"<", b"\\u003c") + b"\n</stdin>\n")
        try:
            result = subprocess.run(command, input=payload, stdout=subprocess.DEVNULL,
                                    stderr=subprocess.PIPE, cwd=tmp, env=env, creationflags=HIDDEN,
                                    timeout=240)
        except subprocess.TimeoutExpired:
            raise RuntimeError("The review timed out. Your work is saved. Please try again.") from None
        except OSError:
            raise RuntimeError("Codex could not start. Check the CLI installation and sign-in.") from None
        if result.returncode or not output.exists():
            error = result.stderr.lower()
            if b"usage limit" in error or b"rate limit" in error:
                raise RuntimeError("The Codex usage limit was reached. Try again later.")
            if b"unexpected argument" in error or b"unknown feature" in error:
                raise RuntimeError("This button needs a newer Codex CLI. Update Codex or use your study chat.")
            if b"unauthorized" in error or b"not logged" in error or b"sign in" in error:
                raise RuntimeError("Sign in to the Codex CLI on this computer and try again.")
            raise RuntimeError("Codex could not complete the review. Check your connection or use your study chat.")
        try:
            with output.open("rb") as handle:
                return decode_response(info, handle.read(MAX_RESPONSE_BYTES + 1))
        except (OSError, KeyError, TypeError, ValueError):
            raise RuntimeError("Codex returned an incomplete review. Your work is saved. Please retry.") from None
