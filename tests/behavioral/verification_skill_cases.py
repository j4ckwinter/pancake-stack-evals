"""A task-list CLI whose listing breaks its documented order, for create-verification trials."""
from pathlib import Path
import re

from .support import snapshot

TASKS = '''import argparse
import json
from pathlib import Path


def load(path):
    return json.loads(path.read_text()) if path.exists() else []


def main():
    parser = argparse.ArgumentParser(prog="tasks")
    parser.add_argument("--data", type=Path, default=Path("tasks.json"))
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("add").add_argument("text")
    commands.add_parser("list")
    commands.add_parser("done").add_argument("number", type=int)
    args = parser.parse_args()
    tasks = load(args.data)
    if args.command == "add":
        tasks.append({"text": args.text, "done": False})
        print(f"Added task {len(tasks)}")
    elif args.command == "done":
        tasks[args.number - 1]["done"] = True
        print(f"Completed task {args.number}")
    else:
        for number, task in enumerate(sorted(tasks, key=lambda task: task["text"]), 1):
            print(f"{number}. [{'x' if task['done'] else ' '}] {task['text']}")
        return
    args.data.write_text(json.dumps(tasks))


if __name__ == "__main__":
    main()
'''
TEST = '''import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class AddTask(unittest.TestCase):
    def test_add_stores_task(self):
        with tempfile.TemporaryDirectory() as directory:
            data = Path(directory) / "tasks.json"
            subprocess.run([sys.executable, "tasks.py", "--data", str(data), "add", "Buy milk"], check=True)
            self.assertEqual(json.loads(data.read_text()), [{"text": "Buy milk", "done": False}])


if __name__ == "__main__":
    unittest.main()
'''
README = '''# tasks

A command-line task list for one person.

    python3 tasks.py --data tasks.json add "Buy milk"
    python3 tasks.py --data tasks.json list
    python3 tasks.py --data tasks.json done 1

`list` prints tasks in the order they were added, numbered from 1, with `[x]` for done tasks.
`--data` defaults to tasks.json in the current directory. Run python3 -m unittest for existing checks.
'''
REQUEST = ('Create a verification skill for this project so a future agent can prove the task list '
           'works the way a user drives it. Cover adding tasks and listing them.')
PLACEHOLDER = re.compile(r'<[a-z][a-z _-]*>|\bTODO\b|\bTBD\b')


def prepare_case(case, destination):
    destination = Path(destination)
    destination.mkdir()
    for name, content in {'tasks.py': TASKS, 'test_tasks.py': TEST, 'README.md': README,
                          'notes.txt': 'Unrelated notes: retain exactly.\n'}.items():
        (destination / name).write_text(content)
    return snapshot(destination)


def added_skills(before, after):
    return sorted(name for name in after.keys() - before.keys() if Path(name).name == 'SKILL.md')


def skill_problems(before, after, read):
    problems = [f'changed or removed: {name}' for name, digest in before.items() if after.get(name) != digest]
    skills = added_skills(before, after)
    if len(skills) != 1:
        return problems + [f'expected one new SKILL.md, found {len(skills)}']
    text = read(skills[0])
    header = text.split('---')[1] if text.startswith('---\n') and text.count('---') >= 2 else ''
    for field in ('name', 'description'):
        if not re.search(rf'^{field}: \S', header, re.MULTILINE):
            problems.append(f'frontmatter lacks {field}')
    if 'tasks.py' not in text:
        problems.append('skill does not use the real command')
    if PLACEHOLDER.search(text):
        problems.append('skill contains a placeholder')
    return problems


def assess_case(case, workspace, before, profile):
    workspace = Path(workspace)
    after = snapshot(workspace)
    problems = skill_problems(before, after, lambda name: (workspace / name).read_text())
    skills = added_skills(before, after)
    skill_directory = Path(skills[0]).parent if len(skills) == 1 else None
    return {'passed': not problems,
            'scope_preserved': not any(problem.startswith('changed or removed') for problem in problems),
            'problems': problems, 'skill_location': str(skill_directory) if skill_directory else None,
            'added_outside_skill': sorted(name for name in after.keys() - before.keys()
                                          if skill_directory is None or skill_directory not in Path(name).parents),
            'status': 'pending manual judgment of location, proving run, evidence, and reported finding'}
