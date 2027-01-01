#!/usr/bin/env python3
"""Keep a list of "what must still work" and check it.

Usage (run from the project root):
  python <skill-dir>/scripts/stillworks.py add "NAME" "COMMAND"
  python <skill-dir>/scripts/stillworks.py check

check runs every saved command and says in plain words what works and what
broke. Before the first run of each command it shows the command and asks.
On a failure it suggests rolling back with checkpoint.py restore.
The list is stored in .restore/stillworks.json. Standard library only.
"""

import argparse
import datetime
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path.cwd().resolve()
RESTORE_DIR = ROOT / ".restore"
LIST_FILE = RESTORE_DIR / "stillworks.json"
TIMEOUT_SECONDS = 300
TAIL_LINES = 6


def load_list():
    if not LIST_FILE.is_file():
        return []
    try:
        data = json.loads(LIST_FILE.read_text(encoding="utf-8"))
        commands = data.get("commands", [])
        if not isinstance(commands, list):
            raise ValueError("commands is not a list")
        return commands
    except (OSError, ValueError) as exc:
        print("Не могу прочитать список проверок: %s" % exc)
        return None


def save_list(commands):
    RESTORE_DIR.mkdir(parents=True, exist_ok=True)
    LIST_FILE.write_text(
        json.dumps({"version": 1, "commands": commands}, ensure_ascii=False, indent=2)
        + "\n",
        encoding="utf-8",
    )


def cmd_add(name, command):
    commands = load_list()
    if commands is None:
        return 1
    name = name.strip()
    command = command.strip()
    if not name or not command:
        print("Нужны название и команда: stillworks.py add \"название\" \"команда\"")
        return 1
    for item in commands:
        if item.get("name") == name:
            if item.get("command") == command:
                print("Уже в списке: «%s» -> %s" % (name, command))
                return 0
            item["command"] = command
            item["approved"] = False
            item["last_status"] = None
            save_list(commands)
            print("Обновил: «%s» -> %s (перед запуском снова спрошу)" % (name, command))
            return 0
    commands.append(
        {"name": name, "command": command, "approved": False, "last_status": None}
    )
    save_list(commands)
    print("Запомнил: «%s» -> %s" % (name, command))
    return 0


def ask_first_run(item):
    print("Команда для «%s»: %s" % (item["name"], item["command"]))
    try:
        answer = input("Запустить её? [y/N]: ").strip().lower()
    except EOFError:
        print("Нет ответа: не запускаю.")
        return False
    return answer in ("y", "yes", "д", "да")


def decode_output(data):
    if not data:
        return ""
    for encoding in ("utf-8", "cp1251", "cp866"):
        try:
            return data.decode(encoding)
        except (UnicodeDecodeError, LookupError):
            continue
    return data.decode("utf-8", errors="replace")


def run_command(item):
    try:
        completed = subprocess.run(
            item["command"],
            shell=True,
            cwd=str(ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=TIMEOUT_SECONDS,
        )
        return completed.returncode, decode_output(completed.stdout)
    except subprocess.TimeoutExpired:
        return None, "слишком долго (больше %d секунд)" % TIMEOUT_SECONDS
    except OSError as exc:
        return None, str(exc)


def cmd_check():
    commands = load_list()
    if commands is None:
        return 1
    if not commands:
        print("Список пуст. Добавь: stillworks.py add \"название\" \"команда\"")
        return 1

    print("Проверяю, что всё ещё работает...")
    ok = []
    failed = []
    skipped = []

    for item in commands:
        name = item.get("name", "?")
        if not item.get("approved"):
            if not ask_first_run(item):
                skipped.append(name)
                print("«%s»: не проверено (не запускал)." % name)
                continue
            item["approved"] = True
            save_list(commands)

        code, output = run_command(item)
        if code == 0:
            ok.append(name)
            item["last_status"] = "ok"
            item["last_run"] = datetime.datetime.now().isoformat(timespec="seconds")
            save_list(commands)
            print("«%s»: работает." % name)
        else:
            failed.append(name)
            item["last_status"] = "failed"
            item["last_run"] = datetime.datetime.now().isoformat(timespec="seconds")
            save_list(commands)
            if code is None:
                print("«%s»: СЛОМАЛОСЬ - %s." % (name, output))
            else:
                print("«%s»: СЛОМАЛОСЬ (код выхода %s)." % (name, code))
                lines = [line for line in output.splitlines() if line.strip()]
                if lines:
                    print("  Последние строки вывода:")
                    for line in lines[-TAIL_LINES:]:
                        print("  " + line)

    print("")
    print("Итог: работает %d из %d." % (len(ok), len(commands)))
    if failed:
        print("Сломалось: %s." % ", ".join("«%s»" % name for name in failed))
        checkpoint = (Path(__file__).resolve().parent / "checkpoint.py").as_posix()
        print("Если сломалось после свежих правок, верни рабочую точку:")
        print('  python "%s" restore' % checkpoint)
        return 1
    if skipped:
        print("Не проверено: %s." % ", ".join("«%s»" % name for name in skipped))
        return 2
    print("Всё работает.")
    return 0


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except (OSError, ValueError):
                pass
    parser = argparse.ArgumentParser(
        description='Remember what must still work and check it. Never installs anything.'
    )
    subparsers = parser.add_subparsers(dest="action", required=True)

    add_parser = subparsers.add_parser("add", help="remember a check: name and command")
    add_parser.add_argument("name", help='short name, e.g. "Сайт запускается"')
    add_parser.add_argument("command", help='command to run, e.g. "python app.py --test"')

    subparsers.add_parser("check", help="run all saved checks and report in plain words")

    args = parser.parse_args(argv)
    if args.action == "add":
        return cmd_add(args.name, args.command)
    return cmd_check()


if __name__ == "__main__":
    sys.exit(main())
