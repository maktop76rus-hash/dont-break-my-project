#!/usr/bin/env python3
"""Back up project files before a risky action and undo the change later.

Usage (run from the project root):
  python <skill-dir>/scripts/undo_guard.py backup PATH [PATH ...]
  python <skill-dir>/scripts/undo_guard.py undo [SNAPSHOT]

Only Python's standard library is used. Snapshots are stored in .restore/.
Secrets and service folders are never copied and are listed in the summary.
"""

import argparse
import datetime
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

ROOT = Path.cwd().resolve()
RESTORE_DIR = ROOT / ".restore"

SERVICE_DIRS = {".git", ".restore"}
SECRET_DIRS = {".ssh", ".aws", ".gnupg", ".kube", ".docker", ".azure"}
SECRET_NAMES = {
    ".env",
    ".envrc",
    ".netrc",
    "_netrc",
    ".npmrc",
    ".pypirc",
    ".git-credentials",
    ".htpasswd",
    ".pgpass",
    ".my.cnf",
    "token.json",
    "tokens.json",
    "auth.json",
    "cookies.json",
    "credentials.json",
    "credentials.yaml",
    "credentials.yml",
    "credentials.toml",
    "credentials.ini",
    "secrets.json",
    "secrets.yaml",
    "secrets.yml",
    "secrets.toml",
    "secrets.ini",
    "secret.json",
    "secret.yaml",
    "secret.yml",
    "secret.toml",
    "secret.ini",
    "id_rsa",
    "id_dsa",
    "id_ecdsa",
    "id_ed25519",
    ".bash_history",
    ".zsh_history",
    ".python_history",
    ".psql_history",
    ".mysql_history",
    ".node_repl_history",
}
SECRET_SUFFIXES = (
    ".pem",
    ".key",
    ".p12",
    ".pfx",
    ".p8",
    ".jks",
    ".keystore",
    ".ppk",
    ".secret",
    ".secrets",
)
SECRET_STEMS = {
    "password",
    "passwords",
    "passwd",
    "secret",
    "secrets",
    "credential",
    "credentials",
    "api_key",
    "api-key",
    "apikey",
    "api_keys",
    "token",
    "tokens",
    "private_key",
    "private-key",
}
SECRET_DATA_SUFFIXES = (
    "",
    ".txt",
    ".json",
    ".yaml",
    ".yml",
    ".toml",
    ".ini",
    ".cfg",
    ".conf",
    ".csv",
    ".tsv",
    ".xml",
    ".properties",
    ".log",
    ".bak",
    ".backup",
)


def sha256_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def relative_text(path):
    try:
        return path.relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def is_link(path):
    if path.is_symlink():
        return True
    is_junction = getattr(path, "is_junction", None)
    return bool(is_junction and is_junction())


def dir_skip_reason(rel_path):
    name = rel_path.name.lower()
    if name in SERVICE_DIRS:
        return "service"
    if name in SECRET_DIRS:
        return "secret"
    return None


def file_skip_reason(rel_path):
    for part in rel_path.parts[:-1]:
        low = part.lower()
        if low in SERVICE_DIRS:
            return "service"
        if low in SECRET_DIRS:
            return "secret"
    name = rel_path.name.lower()
    if name in SECRET_NAMES:
        return "secret"
    if name == ".env" or name.startswith(".env.") or name.endswith(".env"):
        return "secret"
    if name.startswith(("id_rsa", "id_dsa", "id_ecdsa", "id_ed25519")):
        return "secret"
    if name.startswith("service-account") and name.endswith(".json"):
        return "secret"
    if name.startswith("client_secret"):
        return "secret"
    if name.endswith(SECRET_SUFFIXES):
        return "secret"
    stem, suffix = os.path.splitext(name)
    if stem.lower() in SECRET_STEMS and suffix.lower() in SECRET_DATA_SUFFIXES:
        return "secret"
    return None


def format_list(items, limit=8):
    items = list(items)
    if len(items) <= limit:
        return ", ".join(items)
    shown = ", ".join(items[:limit])
    return "%s, ... (+%d more)" % (shown, len(items) - limit)


def collect_files(raw_paths):
    files = []
    skipped = []
    seen_files = set()
    seen_skips = set()

    def add_skip(display_path, reason):
        key = (display_path, reason)
        if key not in seen_skips:
            seen_skips.add(key)
            skipped.append({"path": display_path, "reason": reason})

    def add_file(rel_path):
        rel_text = rel_path.as_posix()
        if rel_text not in seen_files:
            seen_files.add(rel_text)
            files.append(rel_path)

    def walk_directory(abs_dir):
        for current, dirs, filenames in os.walk(abs_dir, topdown=True, followlinks=False):
            current_path = Path(current)
            kept_dirs = []
            for name in sorted(dirs):
                dir_path = current_path / name
                rel_path = dir_path.relative_to(ROOT)
                if is_link(dir_path):
                    add_skip(relative_text(rel_path), "symlink")
                    continue
                reason = dir_skip_reason(rel_path)
                if reason:
                    add_skip(relative_text(rel_path), reason)
                    continue
                kept_dirs.append(name)
            dirs[:] = kept_dirs
            for name in sorted(filenames):
                file_path = current_path / name
                rel_path = file_path.relative_to(ROOT)
                if is_link(file_path):
                    add_skip(relative_text(rel_path), "symlink")
                    continue
                reason = file_skip_reason(rel_path)
                if reason:
                    add_skip(relative_text(rel_path), reason)
                    continue
                if file_path.is_file():
                    add_file(rel_path)
                else:
                    add_skip(relative_text(rel_path), "not a regular file")

    for raw in raw_paths:
        candidate = Path(raw)
        if not candidate.is_absolute():
            candidate = ROOT / candidate
        if is_link(candidate):
            add_skip(relative_text(candidate), "symlink")
            continue
        try:
            resolved = candidate.resolve(strict=False)
        except OSError:
            add_skip(str(raw), "bad path")
            continue
        if resolved != ROOT and ROOT not in resolved.parents:
            add_skip(str(raw), "outside project")
            continue
        rel_path = resolved.relative_to(ROOT)
        if not resolved.exists():
            add_skip(relative_text(rel_path), "not found")
        elif resolved.is_dir():
            reason = dir_skip_reason(rel_path)
            if reason:
                add_skip(relative_text(rel_path), reason)
            else:
                walk_directory(resolved)
        elif resolved.is_file():
            reason = file_skip_reason(rel_path)
            if reason:
                add_skip(relative_text(rel_path), reason)
            else:
                add_file(rel_path)
        else:
            add_skip(relative_text(rel_path), "not a regular file")

    files.sort(key=lambda item: item.as_posix())
    return files, skipped


def print_skipped(skipped):
    secrets = [item["path"] for item in skipped if item["reason"] == "secret"]
    others = [
        "%s (%s)" % (item["path"], item["reason"])
        for item in skipped
        if item["reason"] != "secret"
    ]
    if secrets:
        print("Skipped secrets (not copied): " + format_list(secrets))
    if others:
        print("Skipped other (not copied): " + format_list(others))


def new_snapshot_dir():
    base = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    snapshot = RESTORE_DIR / base
    counter = 2
    while snapshot.exists():
        snapshot = RESTORE_DIR / ("%s-%02d" % (base, counter))
        counter += 1
    return snapshot


def cmd_backup(raw_paths):
    files, skipped = collect_files(raw_paths)
    if not files:
        print("Nothing copied. Do not run the risky action without a backup.")
        print_skipped(skipped)
        return 1

    snapshot = new_snapshot_dir()
    snapshot.mkdir(parents=True)
    entries = []
    try:
        for rel_path in files:
            source = ROOT / rel_path
            destination = snapshot / "files" / rel_path
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)
            entries.append(
                {
                    "path": rel_path.as_posix(),
                    "sha256": sha256_file(destination),
                    "size": destination.stat().st_size,
                }
            )
        manifest = {
            "version": 1,
            "created": datetime.datetime.now().isoformat(timespec="seconds"),
            "files": entries,
            "skipped": skipped,
        }
        (snapshot / "manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    except OSError as exc:
        shutil.rmtree(snapshot, ignore_errors=True)
        print("Backup failed: %s" % exc)
        return 1

    snapshot_rel = relative_text(snapshot)
    script = Path(sys.argv[0]).as_posix()
    print("Snapshot: %s" % snapshot_rel)
    print("Will come back on undo: " + format_list(entry["path"] for entry in entries))
    print(
        "Will NOT come back: skipped secrets/files, new files created after this "
        "backup, and changes outside the project (database, messages, git push, external services)."
    )
    print_skipped(skipped)
    print('Undo: python "%s" undo %s' % (script, snapshot_rel))
    return 0


def find_snapshot(value):
    if value:
        candidate = Path(value)
        if not candidate.is_absolute():
            candidate = ROOT / candidate
        if not candidate.exists():
            alternative = RESTORE_DIR / value
            if alternative.exists():
                candidate = alternative
        candidate = candidate.resolve()
        try:
            candidate.relative_to(RESTORE_DIR.resolve())
        except ValueError:
            return None
        if not (candidate / "manifest.json").is_file():
            return None
        return candidate
    if not RESTORE_DIR.is_dir():
        return None
    snapshots = [
        child
        for child in RESTORE_DIR.iterdir()
        if child.is_dir() and (child / "manifest.json").is_file()
    ]
    if not snapshots:
        return None
    snapshots.sort(key=lambda item: item.name)
    return snapshots[-1]


def safe_relative_path(value):
    rel_path = Path(value)
    if rel_path.is_absolute() or rel_path == Path(".") or ".." in rel_path.parts:
        return None
    return rel_path


def ask_overwrite(rel_text):
    print("Changed since the backup: %s" % rel_text)
    try:
        answer = input("Overwrite with the old copy? [y/N]: ").strip().lower()
    except EOFError:
        print("No answer: kept the newer file.")
        return False
    return answer in ("y", "yes", "д", "да")


def save_overwritten(snapshot, rel_path, target):
    original = snapshot / "overwritten" / rel_path
    destination = original
    counter = 2
    while destination.exists():
        destination = original.with_name(
            "%s-%02d%s" % (original.stem, counter, original.suffix)
        )
        counter += 1
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(target, destination)
    return relative_text(destination)


def cmd_undo(value):
    snapshot = find_snapshot(value)
    if snapshot is None:
        print("Snapshot not found (looked in .restore).")
        return 1
    try:
        manifest = json.loads((snapshot / "manifest.json").read_text(encoding="utf-8"))
        entries = manifest["files"]
        if not isinstance(entries, list):
            raise ValueError("files is not a list")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print("Cannot read manifest: %s" % exc)
        return 1

    restored = []
    unchanged = []
    kept = []
    saved = []
    failed = []

    for entry in entries:
        if not isinstance(entry, dict) or "path" not in entry or "sha256" not in entry:
            failed.append("bad manifest entry")
            continue
        rel_text = str(entry["path"])
        rel_path = safe_relative_path(rel_text)
        if rel_path is None:
            failed.append("%s (unsafe path)" % rel_text)
            continue
        backup_file = snapshot / "files" / rel_path
        if not backup_file.is_file():
            failed.append("%s (backup missing)" % rel_text)
            continue
        try:
            backup_hash = sha256_file(backup_file)
        except OSError as exc:
            failed.append(
                "%s (cannot read backup: %s)" % (rel_text, exc.strerror or exc)
            )
            continue
        if backup_hash != entry["sha256"]:
            failed.append("%s (backup changed)" % rel_text)
            continue

        target = ROOT / rel_path
        try:
            parent_real = target.parent.resolve(strict=False)
        except OSError:
            failed.append("%s (bad path, not restored)" % rel_text)
            continue
        if parent_real != ROOT and ROOT not in parent_real.parents:
            failed.append("%s (path escapes project, not restored)" % rel_text)
            continue
        if target.is_symlink():
            failed.append("%s (now a symlink, not overwritten)" % rel_text)
            continue
        if target.is_dir():
            failed.append("%s (now a directory, not overwritten)" % rel_text)
            continue
        if target.exists() and not target.is_file():
            failed.append("%s (not a regular file, not overwritten)" % rel_text)
            continue

        if target.exists():
            try:
                current_hash = sha256_file(target)
            except OSError:
                failed.append("%s (cannot read current file)" % rel_text)
                continue
            if current_hash == entry["sha256"]:
                unchanged.append(rel_text)
                continue
            if not ask_overwrite(rel_text):
                kept.append(rel_text)
                continue
            try:
                saved.append(save_overwritten(snapshot, rel_path, target))
            except OSError as exc:
                failed.append(
                    "%s (cannot save current version: %s)"
                    % (rel_text, exc.strerror or exc)
                )
                continue

        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(backup_file, target)
        except OSError as exc:
            failed.append("%s (error: %s)" % (rel_text, exc.strerror or exc))
            continue
        restored.append(rel_text)

    print("Snapshot: %s" % relative_text(snapshot))
    print("Restored: " + (format_list(restored) if restored else "nothing"))
    if kept:
        print("Kept newer versions (not overwritten): " + format_list(kept))
    if saved:
        print("Newer copies saved before overwrite: " + format_list(saved))
    if unchanged:
        print("Already matched the backup: " + format_list(unchanged))
    if failed:
        print("Not restored: " + format_list(failed))
    print("New files created after the backup are not deleted.")
    return 1 if failed else 0


def main(argv=None):
    # Windows consoles/pipes often default to a legacy code page (cp1251 and
    # friends); printing a file name outside it would crash the whole run.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except (OSError, ValueError):
                pass
    parser = argparse.ArgumentParser(
        description="Make an undo snapshot before a risky action, or undo it later."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    backup_parser = subparsers.add_parser(
        "backup", help="copy project files and print what will and will not come back"
    )
    backup_parser.add_argument("paths", nargs="+", help="files or folders inside the project")

    undo_parser = subparsers.add_parser(
        "undo", help="restore files from a snapshot; asks before overwriting newer changes"
    )
    undo_parser.add_argument(
        "snapshot", nargs="?", help="snapshot folder (default: the newest in .restore)"
    )

    args = parser.parse_args(argv)
    if args.command == "backup":
        return cmd_backup(args.paths)
    return cmd_undo(args.snapshot)


if __name__ == "__main__":
    sys.exit(main())
