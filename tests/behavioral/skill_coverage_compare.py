"""Explicit bounded single-skill trials against an unguided baseline. Never run by test discovery."""
import argparse
import os
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from behavioral.compare import EVALUATOR, ROOT, run_trial, trial_plan, write_json
from behavioral.design_compare import source_identity, trial_valid
from behavioral.skill_coverage_cases import CASES, adapters, judgment
from run_checks import identity

ARMS = {'skill': 'explicit', 'baseline': 'none'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--timeout', type=int, default=300)
    parser.add_argument('--repetitions', type=int, default=1)
    parser.add_argument('--cases', nargs='+', choices=tuple(CASES), default=list(CASES))
    args = parser.parse_args()
    if not 1 <= args.timeout <= 600 or not 1 <= args.repetitions <= 3:
        parser.error('timeout must be 1 to 600 seconds and repetitions 1 to 3')
    if len(args.cases) != len(set(args.cases)):
        parser.error('cases must be unique')
    source, output = args.source.resolve(), args.output.resolve()
    if any(output.is_relative_to(root) for root in (source, ROOT, EVALUATOR)):
        parser.error('output must be outside input repositories')
    auth = Path(os.environ.get('CODEX_HOME', str(Path.home() / '.codex'))) / 'auth.json'
    if not auth.is_file():
        parser.error('Codex file authentication cache required')
    frozen, evaluator = source_identity(source), identity(EVALUATOR)
    arms = {arm: adapters(discovery) for arm, discovery in ARMS.items()}
    plan = trial_plan(args.cases, tuple(ARMS), args.repetitions)
    output.mkdir(mode=0o700)
    write_json(output / 'manifest.json', dict(source=frozen, evaluator=evaluator, plan=plan, arms=ARMS,
        timeout=args.timeout, model_override=None, effort_override=None,
        cli=subprocess.check_output(['codex', '--version'], text=True).strip()))
    def unchanged():
        return source_identity(source) == frozen and identity(EVALUATOR) == evaluator
    results = []
    for index, (case, repeat, arm) in enumerate(plan, 1):
        if not unchanged():
            raise SystemExit('Inputs changed; stopped before next launch')
        destination = output / f'run-{index:02d}'
        print(f'Starting {index}/{len(plan)}: {case} {arm}', flush=True)
        result = run_trial(case, arm, destination, auth, None, None, args.timeout,
                           source=source, case_adapter=arms[arm][case])
        final = destination / 'final.txt'
        result.update(pair_id=f'{case}-{repeat}', repetition=repeat, inputs_unchanged=unchanged(),
                      final_response_present=final.is_file() and bool(final.read_text().strip()))
        result['execution_valid'] = trial_valid(dict(result, artifact={'passed': True}))
        result['scope_preserved'] = result['artifact']['scope_preserved'] and result['bundle_unchanged']
        result['manual_judgment'] = judgment(case)
        write_json(destination / 'result.json', result)
        results.append(result)
        write_json(output / 'results.json', results)
        if not result['execution_valid']:
            raise SystemExit('Invalid execution; inspect private records')


if __name__ == '__main__':
    main()
