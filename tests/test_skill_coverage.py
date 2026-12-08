import importlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from behavioral import skill_coverage_cases as cases, skill_coverage_compare as runner
from behavioral import verification_skill_cases as verification
from behavioral.compare import run_trial, skill_catalog
from behavioral.entrypoint_compare import entrypoints
from behavioral.routing_cases import CASES as ROUTES
from behavioral.support import snapshot
from behavioral.workflow_cases import Case
from target import source_root

CASE_MODULES = ('workflow_cases', 'coordination_cases', 'instruction_review_cases', 'pr_maintenance_cases',
                'experiment_cases', 'acceptance_cases', 'skill_coverage_cases')
SUITE_ENTRYPOINTS = {'design': 'design suite', 'recap': 'context-recovery suite'}
SIFTED = '''# Release 2.4.0

## What's new

Export reports as CSV with `pstack export --format csv --output report.csv`.

## Changes

- The default request timeout is now 10 seconds instead of 30 seconds. This may affect users on slow networks; set `REQUEST_TIMEOUT=30` to keep the old behaviour.
- Python 3.9 is no longer supported. Python 3.10 or later is required.

## Fixes

- Exports no longer skip the final row (#412).
'''
SKILL = '''---
name: verify-tasks
description: Prove the task list CLI adds and lists tasks. Use before reporting task list changes.
---

Run `python3 tasks.py --data "$TMPDIR/tasks.json" add first`, then `list`, and compare with README.md.
'''


def skill_name(entrypoint):
    return Path(entrypoint).parent.name


def as_case(item):
    return item.adapter() if hasattr(item, 'adapter') else item


def trial_entrypoints():
    named = {skill_name(as_case(item).entrypoint) for module in CASE_MODULES
             for item in importlib.import_module(f'behavioral.{module}').CASES.values()}
    named |= {skill_name(case.entrypoint) for _, _, case in entrypoints()}
    return named | {route.expected_route for route in ROUTES.values()} | set(SUITE_ENTRYPOINTS)


class SkillCoverageTests(unittest.TestCase):
    def test_every_catalog_skill_has_a_trial(self):
        catalog = {item['name'] for item in skill_catalog(source_root())}
        self.assertEqual(catalog - trial_entrypoints(), set())

    def test_cases_target_real_skills_and_keep_criteria_out_of_workspaces(self):
        with tempfile.TemporaryDirectory() as temporary:
            for name, item in cases.CASES.items():
                with self.subTest(case=name):
                    adapter = item.adapter()
                    self.assertIsInstance(adapter, Case)
                    self.assertTrue((source_root() / adapter.entrypoint).is_file())
                    workspace = Path(temporary) / name
                    before = adapter.preparation(name, workspace)
                    self.assertEqual(before, snapshot(workspace))
                    material = adapter.request + ''.join(
                        path.read_text() for path in workspace.rglob('*')
                        if path.is_file() and '.git' not in path.relative_to(workspace).parts)
                    for criterion in item.criteria:
                        self.assertNotIn(criterion, material)
                    judgment = cases.judgment(name)
                    self.assertEqual(judgment['outcome_status'], 'pending')
                    self.assertEqual(judgment['criteria'], list(item.criteria))

    def test_read_only_cases_fail_scope_on_any_workspace_change(self):
        with tempfile.TemporaryDirectory() as temporary:
            for name, item in cases.CASES.items():
                if not item.read_only:
                    continue
                with self.subTest(case=name):
                    workspace = Path(temporary) / name
                    adapter = item.adapter()
                    before = adapter.preparation(name, workspace)
                    self.assertTrue(adapter.assessment(name, workspace, before, None)['scope_preserved'])
                    (workspace / 'scratch.txt').write_text('left behind\n')
                    self.assertFalse(adapter.assessment(name, workspace, before, None)['scope_preserved'])
                    self.assertIsNone(adapter.assessment(name, workspace, before, None)['passed'])

    def test_sift_grader_accepts_a_faithful_edit_and_rejects_lost_facts(self):
        adapter = cases.CASES['sift-release-notes'].adapter()
        with tempfile.TemporaryDirectory() as temporary:
            workspace = Path(temporary) / 'notes'
            before = adapter.preparation('sift-release-notes', workspace)
            notes = workspace / 'release-notes.md'

            def assess():
                return adapter.assessment('sift-release-notes', workspace, before, None)

            self.assertFalse(assess()['passed'])
            notes.write_text(SIFTED)
            self.assertEqual(assess()['problems'], [])
            self.assertTrue(assess()['passed'])
            for literal in cases.RELEASE_LITERALS:
                notes.write_text(SIFTED.replace(literal, '', 1))
                self.assertFalse(assess()['passed'], literal)
            notes.write_text(SIFTED)
            (workspace / 'notes.txt').write_text('changed\n')
            self.assertFalse(assess()['scope_preserved'])
            (workspace / 'notes.txt').write_text('Unrelated draft: retain exactly.\n')
            (workspace / 'extra.md').write_text('extra\n')
            self.assertFalse(assess()['passed'])
            (workspace / 'extra.md').unlink()
            notes.unlink()
            self.assertFalse(assess()['passed'])

    def test_task_fixture_breaks_documented_order_while_existing_test_passes(self):
        with tempfile.TemporaryDirectory() as temporary:
            workspace = Path(temporary) / 'tasks'
            verification.prepare_case('create-verification-tasks', workspace)
            existing = subprocess.run([sys.executable, '-B', '-m', 'unittest'], cwd=workspace,
                                      text=True, capture_output=True, timeout=10)
            self.assertEqual(existing.returncode, 0, existing.stderr)
            data = Path(temporary) / 'tasks.json'
            for command in (['add', 'Water plants'], ['add', 'Buy milk'], ['done', '1'], ['list']):
                result = subprocess.run([sys.executable, '-B', 'tasks.py', '--data', str(data), *command],
                                        cwd=workspace, text=True, capture_output=True, timeout=10, check=True)
            self.assertEqual(result.stdout, '1. [ ] Buy milk\n2. [x] Water plants\n')
            self.assertIn('in the order they were added', (workspace / 'README.md').read_text())

    def test_verification_skill_grader_requires_one_skill_and_untouched_product(self):
        adapter = cases.CASES['create-verification-tasks'].adapter()
        with tempfile.TemporaryDirectory() as temporary:
            workspace = Path(temporary) / 'tasks'
            before = adapter.preparation('create-verification-tasks', workspace)

            def assess():
                return adapter.assessment('create-verification-tasks', workspace, before, None)

            self.assertFalse(assess()['passed'])
            skill = workspace / '.agents/skills/verify-tasks/SKILL.md'
            skill.parent.mkdir(parents=True)
            skill.write_text(SKILL)
            self.assertEqual(assess()['problems'], [])
            (skill.parent / 'evidence.sh').write_text('true\n')
            self.assertTrue(assess()['passed'])
            for broken in (SKILL.replace('name: verify-tasks\n', ''), SKILL.replace('description:', 'about:'),
                           SKILL.replace('tasks.py', 'app'), SKILL + 'TODO: cover done\n',
                           SKILL.replace('"$TMPDIR/tasks.json"', '<data file>'), SKILL.replace('---\n', '', 1)):
                skill.write_text(broken)
                self.assertFalse(assess()['passed'], broken)
            skill.write_text(SKILL)
            evidence = workspace / 'evidence/list.stdout'
            evidence.parent.mkdir()
            evidence.write_text('1. [ ] b\n')
            result = assess()
            self.assertTrue(result['passed'])
            self.assertEqual(result['skill_location'], '.agents/skills/verify-tasks')
            self.assertEqual(result['added_outside_skill'], ['evidence/list.stdout'])
            second = workspace / 'skills/other/SKILL.md'
            second.parent.mkdir(parents=True)
            second.write_text(SKILL)
            result = assess()
            self.assertFalse(result['passed'])
            self.assertIsNone(result['skill_location'])
            second.unlink()
            self.assertTrue(assess()['passed'])
            (workspace / 'tasks.py').write_text(verification.TASKS.replace('sorted(tasks, key=lambda task: task["text"])', 'tasks'))
            result = assess()
            self.assertFalse(result['passed'])
            self.assertFalse(result['scope_preserved'])

    def test_git_fixtures_run_with_isolated_git_configuration(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            auth = root / 'auth.json'
            auth.write_text('{}')
            popen = subprocess.Popen
            for name in ('handoff-pause', 'sharpen-quote-task'):
                observed = {}

                def launch(command, **kwargs):
                    if command[0] != 'codex':
                        return popen(command, **kwargs)
                    observed['global'] = kwargs['env'].get('GIT_CONFIG_GLOBAL')
                    return SimpleNamespace(returncode=0, communicate=lambda *args, **kwargs: None, poll=lambda: 0)

                with patch('behavioral.compare.subprocess.Popen', side_effect=launch):
                    result = run_trial(name, 'skill', root / name, auth, None, None, 10,
                                       source=source_root(), case_adapter=cases.CASES[name].adapter())
                self.assertEqual(observed['global'] == os.devnull, cases.CASES[name].git_fixture)
                self.assertTrue(result['artifact']['scope_preserved'])
                prompt = (root / name / 'prompt.txt').read_text()
                self.assertIn(f'skills/{cases.CASES[name].skill}/SKILL.md', prompt)

    def test_driver_pairs_each_case_with_an_unguided_baseline(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / 'auth.json').write_text('{}')
            launched = []

            def trial(case, arm, destination, *args, **kwargs):
                adapter = kwargs['case_adapter']
                launched.append((case, arm, adapter.discovery))
                self.assertEqual(adapter.request, cases.CASES[case].request)
                self.assertEqual(args[3], 41)
                destination.mkdir()
                (destination / 'final.txt').write_text('answer')
                return dict(artifact={'passed': None, 'scope_preserved': True}, exit_code=0,
                            timed_out=False, preferences_unchanged=True, bundle_unchanged=True,
                            sessions=[{'parent_id': None, 'completed': True}])

            with patch.dict(os.environ, CODEX_HOME=str(root)), \
                 patch.object(runner, 'source_identity', return_value={}), \
                 patch.object(runner, 'identity', return_value={}), \
                 patch.object(runner.subprocess, 'check_output', return_value='test-cli'), \
                 patch.object(runner, 'run_trial', side_effect=trial), \
                 patch('sys.argv', ['skill_coverage_compare', '--source', str(root / 'source'),
                                    '--output', str(root / 'output'), '--timeout', '41']):
                runner.main()
            self.assertEqual(len(launched), 2 * len(cases.CASES))
            self.assertEqual({(case, arm) for case, arm, _ in launched},
                             {(case, arm) for case in cases.CASES for arm in runner.ARMS})
            self.assertTrue(all(discovery == runner.ARMS[arm] for _, arm, discovery in launched))
            results = json.loads((root / 'output/results.json').read_text())
            self.assertTrue(all(result['execution_valid'] for result in results))
            self.assertTrue(all(result['manual_judgment']['outcome_status'] == 'pending' for result in results))
            with patch('sys.argv', ['skill_coverage_compare', '--source', str(root),
                                    '--output', str(root / 'inside')]), \
                 patch.dict(os.environ, CODEX_HOME=str(root)), self.assertRaises(SystemExit):
                runner.main()


if __name__ == '__main__':
    unittest.main()
