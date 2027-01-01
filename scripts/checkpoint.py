#!/usr/bin/env python3
"""Working point: save project files and come back to them later.

Usage (run from the project root):
  python <skill-dir>/scripts/checkpoint.py save [PATH ...]   (default: whole project)
  python <skill-dir>/scripts/checkpoint.py restore

save copies the files into .restore/checkpoint/ (secrets, service folders and
symlinks are skipped and listed). restore asks first, saves the current
versions into .restore/checkpoint-restore-backup/<time>/ and only then puts
the saved files back. Only Python's standard library is used.
"""

import argparse
import datetime
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import undo_guard

ROOT = undo_guard.ROOT
RESTORE_DIR = undo_guard.RESTORE_DIR
CHECKPOINT_DIR = RESTORE_DIR / "checkpoint"
BACKUP_ROOT = RESTORE_DIR / "checkpoint-restore-backup"


def new_backup_dir():
    base = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    candidate = BACKUP_ROOT / base
    counter = 2
    while candidate.exists():
        candidate = BACKUP_ROOT / ("%s-%02d" % (base, counter))
        counter += 1
    return candidate


def cmd_save(raw_paths):
    files, skipped = undo_guard.collect_files(raw_paths)
    if not files:
        print("Nothing saved. Check the paths.")
        undo_guard.print_skipped(skipped)
        return 1

    tmp = RESTORE_DIR / "checkpoint.tmp"
    if tmp.exists():
        shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    entries = []
    try:
        for rel_path in files:
            source = ROOT / rel_path
            destination = tmp / "files" / rel_path
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)
            entries.append(
                {
                    "path": rel_path.as_posix(),
                    "sha256": undo_guard.sha256_file(destination),
                    "size": destination.stat().st_size,
                }
            )
        manifest = {
            "version": 1,
            "created": datetime.datetime.now().isoformat(timespec="seconds"),
            "files": entries,
            "skipped": skipped,
        }
        (tmp / "manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    except OSError as exc:
        shutil.rmtree(tmp, ignore_errors=True)
        print("Save failed: %s" % exc)
        return 1

    old = RESTORE_DIR / "checkpoint.old"
    if old.exists():
        shutil.rmtree(old, ignore_errors=True)
    if CHECKPOINT_DIR.exists():
        CHECKPOINT_DIR.rename(old)
    tmp.rename(CHECKPOINT_DIR)
    if old.exists():
        shutil.rmtree(old, ignore_errors=True)

    script = Path(sys.argv[0]).as_posix()
    print("Working point saved: %s" % undo_guard.relative_text(CHECKPOINT_DIR))
    print("Saved files: " + undo_guard.format_list(e["path"] for e in entries))
    undo_guard.print_skipped(skipped)
    print(
        "Secrets and skipped files were not saved. New files created after "
        "this save are not deleted by restore."
    )
    print('Restore: python "%s" restore' % script)
    return 0


def ask_restore(count, created):
    print("Working point saved at %s (%d files)." % (created, count))
    try:
        answer = (
            input("Restore it? Current versions will be saved first [y/N]: ")
            .strip()
            .lower()
        )
    except EOFError:
        print("No answer: nothing changed.")
        return False
    return answer in ("y", "yes", "д", "да")


def cmd_restore():
    manifest_path = CHECKPOINT_DIR / "manifest.json"
    if not manifest_path.is_file():
        print(
            'No working point saved yet. Run: python "%s" save'
            % Path(sys.argv[0]).as_posix()
        )
        return 1
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        entries = manifest["files"]
        if not isinstance(entries, list):
            raise ValueError("files is not a list")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print("Cannot read working point: %s" % exc)
        return 1

    if not ask_restore(len(entries), manifest.get("created", "?")):
        print("Cancelled: nothing changed.")
        return 2

    backup_dir = new_backup_dir()
    backup_entries = []
    restored = []
    unchanged = []
    failed = []

    for entry in entries:
        if not isinstance(entry, dict) or "path" not in entry or "sha256" not in entry:
            failed.append("bad manifest entry")
            continue
        rel_text = str(entry["path"])
        rel_path = undo_guard.safe_relative_path(rel_text)
        if rel_path is None:
            failed.append("%s (unsafe path)" % rel_text)
            continue
        saved_file = CHECKPOINT_DIR / "files" / rel_path
        if not saved_file.is_file():
            failed.append("%s (saved copy missing)" % rel_text)
            continue
        try:
            saved_hash = undo_guard.sha256_file(saved_file)
        except OSError as exc:
            failed.append(
                "%s (cannot read saved copy: %s)" % (rel_text, exc.strerror or exc)
            )
            continue
        if saved_hash != entry["sha256"]:
            failed.append("%s (saved copy changed)" % rel_text)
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
        if undo_guard.is_link(target):
            failed.append("%s (now a symlink, not restored)" % rel_text)
            continue
        if target.is_dir():
            failed.append("%s (now a directory, not restored)" % rel_text)
            continue
        if target.exists() and not target.is_file():
            failed.append("%s (not a regular file, not restored)" % rel_text)
            continue

        if target.exists():
            try:
                current_hash = undo_guard.sha256_file(target)
            except OSError:
                failed.append("%s (cannot read current file)" % rel_text)
                continue
            if current_hash == entry["sha256"]:
                unchanged.append(rel_text)
                continue
            saved_current = backup_dir / "files" / rel_path
            try:
                saved_current.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(target, saved_current)
                backup_entries.append(
                    {
                        "path": rel_path.as_posix(),
                        "sha256": undo_guard.sha256_file(saved_current),
                        "size": saved_current.stat().st_size,
                    }
                )
            except OSError as exc:
                failed.append(
                    "%s (cannot save current version: %s)"
                    % (rel_text, exc.strerror or exc)
                )
                continue

        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(saved_file, target)
        except OSError as exc:
            failed.append("%s (error: %s)" % (rel_text, exc.strerror or exc))
            continue
        restored.append(rel_text)

    if backup_entries:
        try:
            backup_dir.mkdir(parents=True, exist_ok=True)
            (backup_dir / "manifest.json").write_text(
                json.dumps(
                    {
                        "version": 1,
                        "created": datetime.datetime.now().isoformat(timespec="seconds"),
                        "files": backup_entries,
                        "skipped": [],
                    },
                    ensure_ascii=False,
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
            )
        except OSError as exc:
            failed.append("cannot write restore backup manifest: %s" % exc)

    print("Restored: " + (undo_guard.format_list(restored) if restored else "nothing"))
    if unchanged:
        print("Already matched the working point: " + undo_guard.format_list(unchanged))
    if failed:
        print("Not restored: " + undo_guard.format_list(failed))
    if backup_entries:
        backup_rel = undo_guard.relative_text(backup_dir)
        print("Current versions saved before overwrite: %s" % backup_rel)
        print(
            'Rollback of this restore: python "<skill-dir>/scripts/undo_guard.py" undo %s'
            % backup_rel
        )
    print(
        "New files created after the save are not deleted. Secrets were not "
        "saved and are not restored."
    )
    return 1 if failed else 0


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except (OSError, ValueError):
                pass
    parser = argparse.ArgumentParser(
        description="Save a working point and restore it later. Never installs anything."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    save_parser = subparsers.add_parser(
        "save", help="copy project files into .restore/checkpoint/ (default: whole project)"
    )
    save_parser.add_argument(
        "paths", nargs="*", help="files or folders inside the project (default: .)"
    )

    subparsers.add_parser(
        "restore", help="ask first, save current versions, then put the saved files back"
    )

    args = parser.parse_args(argv)
    if args.command == "save":
        return cmd_save(args.paths or ["."])
    return cmd_restore()


if __name__ == "__main__":
    sys.exit(main())
