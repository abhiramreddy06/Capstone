from pathlib import Path

ROOT = Path("cli-task-manager")

FILES = {
    "pyproject.toml": r"""[build-system]
requires = ["setuptools>=61.0"]
build-backend = "setuptools.build_meta"

[project]
name = "taskmgr"
version = "0.1.0"
description = "A clean command-line task manager built with argparse."
requires-python = ">=3.9"
dependencies = []

[project.optional-dependencies]
dev = ["pytest>=7.0"]

[project.scripts]
taskmgr = "taskmgr.cli:main"
""",

    "taskmgr/__init__.py": r"""# CLI Task Manager package
""",

    "taskmgr/storage.py": r"""import json
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

DEFAULT_DB_PATH = Path.home() / ".taskmgr_tasks.json"


def load_tasks(db_path: Path = DEFAULT_DB_PATH) -> List[Dict]:
    if not db_path.exists():
        return []
    try:
        return json.loads(db_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []


def save_tasks(tasks: List[Dict], db_path: Path = DEFAULT_DB_PATH) -> None:
    db_path.write_text(json.dumps(tasks, indent=2), encoding="utf-8")


def validate_date(date_str: Optional[str]) -> Optional[str]:
    if date_str is None:
        return None
    datetime.strptime(date_str, "%Y-%m-%d")
    return date_str


def add_task(
    title: str, due_date: Optional[str] = None, db_path: Path = DEFAULT_DB_PATH
) -> Dict:
    validate_date(due_date)
    tasks = load_tasks(db_path)
    next_id = max((t["id"] for t in tasks), default=0) + 1
    task = {
        "id": next_id,
        "title": title,
        "status": "pending",
        "due_date": due_date,
    }
    tasks.append(task)
    save_tasks(tasks, db_path)
    return task


def list_tasks(
    status: Optional[str] = None,
    due_before: Optional[str] = None,
    due_on: Optional[str] = None,
    db_path: Path = DEFAULT_DB_PATH,
) -> List[Dict]:
    validate_date(due_before)
    validate_date(due_on)
    tasks = load_tasks(db_path)

    if status:
        tasks = [t for t in tasks if t["status"] == status]
    if due_on:
        tasks = [t for t in tasks if t.get("due_date") == due_on]
    if due_before:
        tasks = [
            t for t in tasks
            if t.get("due_date") and t["due_date"] <= due_before
        ]
    return tasks


def complete_task(task_id: int, db_path: Path = DEFAULT_DB_PATH) -> Optional[Dict]:
    tasks = load_tasks(db_path)
    for task in tasks:
        if task["id"] == task_id:
            task["status"] = "done"
            save_tasks(tasks, db_path)
            return task
    return None


def delete_task(task_id: int, db_path: Path = DEFAULT_DB_PATH) -> bool:
    tasks = load_tasks(db_path)
    updated = [t for t in tasks if t["id"] != task_id]
    if len(updated) == len(tasks):
        return False
    save_tasks(updated, db_path)
    return True
""",

    "taskmgr/cli.py": r"""import argparse
import sys
from pathlib import Path
from typing import List, Optional

from taskmgr import storage


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="taskmgr",
        description="Command-line task manager with status and due-date filtering.",
    )
    parser.add_argument(
        "--db",
        type=Path,
        default=storage.DEFAULT_DB_PATH,
        help="Path to JSON storage file (default: ~/.taskmgr_tasks.json)",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    add_parser = subparsers.add_parser("add", help="Add a new task")
    add_parser.add_argument("title", help="Task description")
    add_parser.add_argument("--due", default=None, help="Due date (YYYY-MM-DD)")

    list_parser = subparsers.add_parser("list", help="List tasks with optional filters")
    list_parser.add_argument("--status", choices=["pending", "done"], help="Filter by status")
    list_parser.add_argument("--due-on", help="Filter tasks due on date (YYYY-MM-DD)")
    list_parser.add_argument("--due-before", help="Filter tasks due on or before date (YYYY-MM-DD)")

    done_parser = subparsers.add_parser("done", help="Mark a task as completed")
    done_parser.add_argument("id", type=int, help="Task ID")

    del_parser = subparsers.add_parser("delete", help="Delete a task")
    del_parser.add_argument("id", type=int, help="Task ID")

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "add":
            task = storage.add_task(args.title, due_date=args.due, db_path=args.db)
            due_str = f" (due {task['due_date']})" if task["due_date"] else ""
            print(f"Added [{task['id']}] {task['title']}{due_str}")

        elif args.command == "list":
            tasks = storage.list_tasks(
                status=args.status,
                due_before=args.due_before,
                due_on=args.due_on,
                db_path=args.db,
            )
            if not tasks:
                print("No matching tasks found.")
                return 0
            for t in tasks:
                mark = "done" if t["status"] == "done" else "todo"
                due = f" | due: {t['due_date']}" if t["due_date"] else ""
                print(f"[{mark}] {t['id']}: {t['title']}{due}")

        elif args.command == "done":
            task = storage.complete_task(args.id, db_path=args.db)
            if not task:
                print(f"Task {args.id} not found.", file=sys.stderr)
                return 1
            print(f"Completed [{task['id']}] {task['title']}")

        elif args.command == "delete":
            removed = storage.delete_task(args.id, db_path=args.db)
            if not removed:
                print(f"Task {args.id} not found.", file=sys.stderr)
                return 1
            print(f"Deleted task {args.id}")

    except ValueError:
        print("Error: Dates must follow YYYY-MM-DD format.", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
""",

    "tests/test_cli.py": r"""from taskmgr.cli import main


def test_add_and_list_tasks(tmp_path, capsys):
    db = tmp_path / "tasks.json"
    assert main(["--db", str(db), "add", "Finish capstone", "--due", "2026-12-15"]) == 0
    assert main(["--db", str(db), "list"]) == 0

    out = capsys.readouterr().out
    assert "Finish capstone" in out
    assert "2026-12-15" in out


def test_filter_by_status(tmp_path, capsys):
    db = tmp_path / "tasks.json"
    main(["--db", str(db), "add", "Write code"])
    main(["--db", str(db), "add", "Push to GitHub"])
    main(["--db", str(db), "done", "1"])
    capsys.readouterr()

    assert main(["--db", str(db), "list", "--status", "done"]) == 0
    done_out = capsys.readouterr().out
    assert "Write code" in done_out
    assert "Push to GitHub" not in done_out

    assert main(["--db", str(db), "list", "--status", "pending"]) == 0
    pending_out = capsys.readouterr().out
    assert "Push to GitHub" in pending_out
    assert "Write code" not in pending_out


def test_filter_by_due_date(tmp_path, capsys):
    db = tmp_path / "tasks.json"
    main(["--db", str(db), "add", "Urgent task", "--due", "2026-12-14"])
    main(["--db", str(db), "add", "Later task", "--due", "2026-12-25"])
    capsys.readouterr()

    assert main(["--db", str(db), "list", "--due-before", "2026-12-15"]) == 0
    out = capsys.readouterr().out
    assert "Urgent task" in out
    assert "Later task" not in out


def test_delete_task_and_missing_id(tmp_path, capsys):
    db = tmp_path / "tasks.json"
    main(["--db", str(db), "add", "Temp task"])
    assert main(["--db", str(db), "delete", "1"]) == 0
    assert main(["--db", str(db), "delete", "99"]) == 1
""",

    ".gitignore": r"""__pycache__/
*.py[cod]
*.egg-info/
.pytest_cache/
dist/
build/
.venv/
""",
}

for rel_path, content in FILES.items():
    full_path = ROOT / rel_path
    full_path.parent.mkdir(parents=True, exist_ok=True)
    full_path.write_text(content, encoding="utf-8")

print("Successfully created cli-task-manager!")
