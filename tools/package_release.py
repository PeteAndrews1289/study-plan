"""Build and verify Study Plan release archives from a clean checkout. Never publish."""
import argparse
import hashlib
import io
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tempfile
from zipfile import BadZipFile, ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import study


def require(ok, message):
    if not ok:
        raise ValueError(message)


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def public_file(name, content):
    """Block known private filenames and exported workbooks before archiving."""
    path = PurePosixPath(name)
    parts = tuple(part.casefold() for part in path.parts)
    require(parts and path.as_posix() == name and not path.is_absolute()
            and not any(c in name for c in ("\\", ":", "\r", "\n", "\0"))
            and ".." not in parts, "Unsafe archive path")
    require(not set(parts).intersection({"personal", "private", "learner-data", ".git", "__pycache__"})
            and not any(".private" in part or part.startswith(".env") for part in parts)
            and not parts[-1].endswith((".local.md", ".ics", ".log", ".lock", ".pyc", ".key", ".pem",
                                        ".webm", ".m4a", ".mp3", ".wav", ".ogg", ".reserved")),
            f"Refusing private or temporary file {name}")
    if path.suffix.lower() == ".html" and b'id="progress"' in content:
        require(content.count(b'id="progress"') == 1 and
                b'<script id="progress" type="application/json">null</script>' in content
                and b'"tutor":{' not in content, f"Saved learner history in {name}")


def snapshot():
    require(not git("status", "--porcelain", "--untracked-files=all"), "Commit or set aside local changes first")
    revision = git("rev-parse", "HEAD").strip()
    # Only ordinary Git blobs belong in a release. Archive by commit so ignored
    # personal workspaces and developer files never enter the input set.
    names = set()
    for row in git("ls-tree", "-rz", revision.decode()).split(b"\0"):
        if row:
            metadata, name = row.split(b"\t", 1)
            require(metadata.split()[0] in (b"100644", b"100755"), "Exclude symlinks and submodules")
            names.add(name.decode())
    require(len({name.casefold() for name in names}) == len(names), "Case-insensitive filename collision")
    with ZipFile(io.BytesIO(git("archive", "--format=zip", revision.decode()))) as source:
        data = {entry.filename: source.read(entry) for entry in source.infolist() if not entry.is_dir()}
    require(names == data.keys(), "The source archive must contain every tracked file")
    for name, content in data.items():
        public_file(name, content)
        require((ROOT / name).read_bytes() == content, f"Checkout differs from release at {name}")
    return revision, data


def write_archive(path, revision, files):
    with ZipFile(path, "x", compression=ZIP_DEFLATED, compresslevel=9) as archive:
        archive.comment = revision
        for name in sorted(files):
            item = ZipInfo(name)  # Fixed 1980 timestamp for repeatable local builds.
            item.create_system = 3
            item.external_attr = 0o100644 << 16
            archive.writestr(item, files[name], compress_type=ZIP_DEFLATED, compresslevel=9)


def verify_archive(path, revision, files, target):
    require(path.is_file() and not path.is_symlink(), f"Expected a regular archive at {path.name}")
    with ZipFile(path) as archive:
        require(archive.comment == revision, f"Wrong Git revision in {path.name}")
        require(archive.namelist() == sorted(files), f"Unexpected contents or duplicate entry in {path.name}")
        for entry in archive.infolist():
            expected = files[entry.filename]
            require(entry.file_size == len(expected) and entry.external_attr >> 16 == 0o100644
                    and archive.read(entry) == expected, f"Unexpected file in {path.name} at {entry.filename}")
        # The full names, modes and file bytes were checked against the clean commit.
        archive.extractall(target)


def test_extracted(work, source, standalone):
    project = work / "Project with spaces"
    project.mkdir()
    env = dict(os.environ, PYTHONPATH="", PYTHONUTF8="1", PYTHONNOUSERSITE="1")

    def run(*args):
        return subprocess.check_output([sys.executable, "-B", *args], cwd=source, env=env).decode("utf-8")

    require(run("study.py", "--version").strip() == "Study Plan " + study.VERSION, "Incorrect packaged version")
    run("study.py", "install", "--project", project)
    again = run("study.py", "install", "--project", project)
    require("already current" in again, "Reinstall should leave the project unchanged")
    require("Project installation current" in run("study.py", "doctor", "--project", project),
            "Installed project failed its setup check")

    def tree(folder):
        return {path.relative_to(folder).as_posix(): path.read_bytes()
                for path in folder.rglob("*") if path.is_file()}

    installed = project / study.SKILL
    require(tree(installed) == tree(standalone), "Project install and standalone archive differ")
    examples = sorted((source / "examples").rglob("*.json"))
    require(examples, "No examples found in the release")
    examples.extend(source / "docs/labs" / (name + ".json") for name in study.LABS)
    for index, spec in enumerate(examples):
        output = work / f"exercise-{index}.html"
        run(standalone / "scripts/build_workbook.py", spec, output, "--public-example")
        require(output.read_bytes() == spec.with_suffix(".html").read_bytes(),
                f"Rebuild {spec.relative_to(source)} and its HTML before release")
    run("tools/build_demo.py", work / "public")
    require((work / "public/index.html").is_file(), "Missing gallery index")
    print(f"Verified project install, standalone skill, {len(examples)} workbooks and a clean demo build.")


def require_release_evidence(tag, files):
    """Catch premature v1.0.0 tag preparation. People review the evidence itself."""
    if tag != "v1.0.0":
        return
    path = "docs/release-readiness.md"
    report = files.get(path, b"").decode("utf-8")
    rows = [[part.strip() for part in line.split("|")[1:-1]]
            for line in report.splitlines() if line.startswith("|") and line.endswith("|")]
    pending = []
    for check in ("First use", "Equal time", "Devices and access", "New installation", "Supported release"):
        matches = [row for row in rows if row and row[0] == check]
        if len(matches) == 1 and len(matches[0]) == 3:
            _, state, link = matches[0]
            record = re.fullmatch(r"\[[^\[\]]+\]\(([A-Za-z0-9_-]+\.md)\)", link)
            if state == "CLEAR" and record:
                name = "docs/" + record[1]
                if name != path and files.get(name, b"").strip():
                    continue
        pending.append(check)
    require(not pending, "Review " + path + " before v1.0.0. Pending checks include " + ", ".join(pending))


def release(output, tag=None, verify=False):
    expected = "v" + study.VERSION
    require(re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+(?:-[A-Za-z0-9.-]+)?", expected), "Invalid version")
    require(tag is None or tag == expected, f"Expected tag {expected}")
    output = output.expanduser().resolve()
    require(output != ROOT and ROOT not in output.parents, "Use a release folder outside the repository")
    if verify:
        require(output.is_dir(), "Choose a release folder to verify")
    else:
        require(not output.exists() or (output.is_dir() and not any(output.iterdir())),
                "Choose a new or empty release folder")
    revision, source = snapshot()
    require_release_evidence(tag, source)
    prefix = "study-plan-" + study.VERSION
    skill = study.bundle()
    require({study.SKILL.as_posix() + "/" + k for k in skill}
            == {k for k in source if k.startswith(study.SKILL.as_posix() + "/")},
            "The installed file list must cover every tracked skill file")
    archives = {
        f"study-plan-{expected}.zip": {f"{prefix}/{k}": v for k, v in source.items()},
        f"study-plan-skill-{expected}.zip": {"study-plan/" + k: v for k, v in skill.items()},
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as staging:
        work = Path(staging)
        package = output if verify else work / "release"
        if not verify:
            package.mkdir()
        manifest = []
        for name, files in archives.items():
            path = package / name
            if not verify:
                write_archive(path, revision, files)
            verify_archive(path, revision, files, work)
            manifest.append(hashlib.sha256(path.read_bytes()).hexdigest() + "  " + name + "\n")
        checksums = "".join(manifest).encode("ascii")
        if verify:
            require((package / "SHA256SUMS").read_bytes() == checksums, "Checksums do not match")
        else:
            (package / "SHA256SUMS").write_bytes(checksums)
        test_extracted(work, work / prefix, work / "study-plan")
        if not verify:
            output.mkdir(exist_ok=True)
            for path in package.iterdir():
                with (output / path.name).open("xb") as dest:
                    dest.write(path.read_bytes())
    print(f"{'Verified' if verify else 'Built'} {expected} at {revision.decode()} in {output}")
    print(checksums.decode("ascii"), end="")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New or empty directory outside this repository")
    parser.add_argument("--tag", help="Require this version, e.g. v0.5.0")
    parser.add_argument("--verify", action="store_true", help="Check existing archives and SHA256SUMS")
    args = parser.parse_args()
    try:
        release(args.output, args.tag, args.verify)
    except (ValueError, OSError, BadZipFile, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
