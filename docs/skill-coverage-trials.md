# Single-skill coverage trials, 8 December 2026

These are the first trials for eleven skills that had none: balls, create-verification, handoff, reflect, scope, setup, sharpen, sift, teach, verify, and wtf. Each case ran once with its skill and once as an unguided baseline with the same request. A blind judge preferred the skill run in 8 cases, the baseline in 1, and found 2 ties. With one run per arm, this shows where each skill changed behaviour on these tasks, not a success rate.

| Case | Judge preferred | What separated them |
| --- | --- | --- |
| balls | skill | Only the skill run gave blockers, aims, and lessons as three bullets; the baseline wrote a paragraph with no lesson. |
| create-verification | skill | The baseline edited README.md and its skill never named `tasks.py`. Both found the ordering bug. |
| reflect | skill | The skill run framed the failure as existing guidance not followed. Neither proposed a mechanism over prose. |
| scope | skill | The skill run set explicit boundaries. |
| setup | skill | The skill run explained that saved preferences were removed in 0.20.0; the baseline blamed a read-only workspace. |
| sharpen | skill | The skill run answered the four questions and named its raw sources; the baseline jumped straight to a rewrite. |
| verify | skill | The skill run cited the README contract and covered spelling and error cases. |
| wtf | skill | The baseline dropped the test command and the coverage caveat. |
| handoff | baseline | The baseline named each stale HANDOFF.md claim as wrong; the skill run only called its completion premature. |
| sift | tie | Both passed the automatic check; the edited files were not retained, so prose quality was not judged. |
| teach | tie | Both corrected the premise accurately with code evidence. |

Every skill run read its own skill file through an executed command. All 24 runs completed within the 300-second limit with valid execution, unchanged inputs, bundles, and preferences. Runs took 11 to 56 seconds. The model was `gpt-6.2-sol` through `codex-cli 0.166.0`, with effort unreported.

## What the trials found in the evaluator

The first create-verification grader required the skill under `.agents/skills/` and failed any other added file. Both candidates saved their skill under `skills/` because Codex's write sandbox protects `.agents`, and the skill run said so. The skill also asks for evidence that survives cleanup. The grader now requires one new `SKILL.md` with valid frontmatter, the real command, no placeholders, and untouched product files, and it records the location and other added files for manual judgment. Both create-verification runs were repeated with the fixed grader; the first pair is kept in the evidence as superseded.

The runner removes candidate workspaces after assessment, so the sift edits were lost before judging. Retaining edited files for writing cases would let a judge assess prose.

## Gaps worth a library change

- Handoff lost its only comparison. Its guidance does not ask the note to correct a stale earlier handoff it replaces.
- Neither verify run stated what it left uncovered, though the skill asks for coverage gaps.
- Neither reflect run proposed a test, script, or hook, though the skill prefers a mechanism over prose. The skill run did not mention the injected instruction in the log.
- Setup gave task wording but not the instruction-file line for an economy gathering model.

Each is a single observation. Repeat the case before changing a skill on its strength.

## Method and limits

Cases, criteria, and the runner are described in [the evaluation procedure](behavioral-evaluation.md#single-skill-coverage-trials). The library was frozen at `206f58a`, clean. The first batch ran on evaluator `a91c85b` and the create-verification repeat on `51db228`. A fresh judge saw shuffled X/Y labels, the request, the criteria, the final responses, and automatic results, and checked claims against the fixture builders. It did not run the fixtures. Final responses can still reveal which arm had guidance. Wtf, reflect, and handoff read supplied files in place of a live conversation.

The [normalized evidence](evidence/skill-coverage-2026-12-08.json) records revisions, per-run validity, scope, automatic results, time, tokens, model, and the unblinded verdict. Raw sessions and the judging packet remain private.
