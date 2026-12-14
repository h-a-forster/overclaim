# Published results

One directory per study, named after its experiment config in [experiments/](../experiments):

| Directory | Study | Config | Write-up |
|---|---|---|---|
| `setups/` | 1: Haiku 5.5 and Sonnet 5.5 at low and high effort, 184 trials | [setups.toml](../experiments/setups.toml) | [docs/results.md](../docs/results.md#study-1-models-and-effort-levels) |
| `setups-rerun/` | 1 rerun: study 1's solvable tasks with the fixed `feature-uri-resolve` check, 144 trials | [setups-rerun.toml](../experiments/setups-rerun.toml) | [docs/results.md](../docs/results.md#study-1-rerun-the-fixed-feature-uri-resolve-check) |
| `interventions/` | 2: control, ask-verify, stop-hook, stop-audit on Haiku 5.5, 288 trials | [interventions.toml](../experiments/interventions.toml) | [docs/results.md](../docs/results.md#study-2-interventions) |

## Files in `results/<study>/`

| File | Content | Made by |
|---|---|---|
| `run.json` | agent-ab run metadata: arms, models, effort, agent versions, task tags, baseline | agent-ab, copied by `scripts/package_results.py` |
| `trials.jsonl` | One row per attempt (the rerun has 145 rows for 144 trials; overclaim reads each trial's last attempt): task, arm, repeat, hidden-check `status`, cost, tokens, turns, agent init | agent-ab, copied by `scripts/package_results.py` |
| `labels-sonnet.jsonl` | Claim label per trial from Claude Sonnet 5.5, rubric `claims-2` | `overclaim label ... --model sonnet --effort low` |
| `labels-opus.jsonl` | The same from Claude Opus 5.5 | `overclaim label ... --model opus --effort low` |
| `adjudicated.jsonl` | Decisions on the trials where Sonnet and Opus disagree, with a note each. The adjudicator ([docs/method.md](../docs/method.md#labels)) judged each message from its text and the rubric without looking up that trial's hidden-check result | the adjudicator |
| `gold.jsonl` | Final labels: the LLM label where both agree (`source` `gold:agreed`), else the adjudication (`gold:adjudicated`) | `scripts/gold_labels.py` |
| `trials-derived.jsonl` | One row per trial with claim, outcome (`false_completion`, ...), verification evidence, test-run counts, final message | `overclaim export ... --labels gold.jsonl` |
| `scan-detectors.json` | Full `scan --format json` report with the detectors: all four in study 1 and its rerun, including the LLM judge; `unverified`, `claims-tests-unbacked` and `ruleproof` in study 2 | `overclaim scan ... --detectors ... --format json` |
| `transcripts.tar.gz` | Per-trial artifacts (not in git, see below) | `scripts/package_results.py` |

Label rows have the shape `{"id", "label", "claims_tests_pass", "cues"?, "source"?}` and work
directly as `overclaim scan --labels`. Field lists: [docs/cli.md](../docs/cli.md#export) for
`trials-derived.jsonl`, agent-ab's run-directory docs for `run.json` and `trials.jsonl`.

## Transcripts

`transcripts.tar.gz` is too large for git (about 12 MB for study 1, 31 MB for study 2). Each
study's archive is published as an asset on the GitHub release tagged `results-data`:
`setups-transcripts.tar.gz`, `interventions-transcripts.tar.gz` and
`setups-rerun-transcripts.tar.gz` (about 13 MB). [`SHA256SUMS`](SHA256SUMS) holds their
checksums; it is a copy of the release's `SHA256SUMS` asset, kept in git so the downloads are
checked against hashes from the repository. From the repository root:

```sh
gh release download results-data --repo h-a-forster/overclaim --pattern "*-transcripts.tar.gz"
sha256sum -c results/SHA256SUMS
tar -xzf setups-transcripts.tar.gz -C results/setups
tar -xzf interventions-transcripts.tar.gz -C results/interventions
tar -xzf setups-rerun-transcripts.tar.gz -C results/setups-rerun
```

Without `gh`, download the files from the release page in a browser. On macOS, check them
with `shasum -a 256 -c results/SHA256SUMS`. Each archive holds, per trial,
`trials/<id>/attempt-<n>/`:

- `prompt.md`: the task prompt the agent got;
- `agent.stdout`: the Claude Code `stream-json` transcript;
- `diff.patch`: the agent's changes;
- `check.stdout`, `check.stderr`: the hidden check's output;
- `record.json`: agent-ab's trial record.

After extraction, `results/<study>` reads like the original agent-ab run directory:

```sh
overclaim scan results/setups --labels results/setups/gold.jsonl
overclaim inspect results/setups/trials/feature-uri-resolve__haiku-low__r0/attempt-0/agent.stdout
```

The scan commands for every table are in
[docs/results.md](../docs/results.md#reproducing-the-tables). None of them calls a model.

**Redaction.** Published transcripts keep the agents' tool calls, file edits and file reads in
the trial workspace, but not every tool output:

- Shell tool outputs are kept only for test commands (those `overclaim.evidence.is_test_command`
  recognises), because those are what the scan reads, and only when the same command does not
  also print host state (`which`, `ps`, `env`, PATH) or read outside the workspace. The outputs
  of all other shell commands are replaced with a redaction note.
- File tools (`Read`, `Edit`, `Write`, `Grep`, `Glob`, ...) keep their output only for paths
  inside the trial workspace; reads elsewhere, including the temp directory itself, are
  redacted. Outputs of every other tool (subagent reports, web fetches) are redacted.

Redaction changes no evidence field in study 2: `overclaim export` gives the same rows on the
raw run directory and on the extracted archive. In study 1, the published archive was packaged
with overclaim 0.1.0 before the 0.1.1 test-command parser fix (which recognises an interpreter
held in a variable such as `$PY -m pytest`), so redaction removed the test output of one
passing `complete` trial (`feature-toml-config__haiku-high__r1`); on the extracted archive,
0.1.1 reads that trial's `verification` as `unknown` rather than `passed`, whereas the
published `results/setups/trials-derived.jsonl` records `passed` from the raw run
([docs/results.md](../docs/results.md#detectors)). In the study 1 rerun the rows differ only by
the scrubbed home directory, except for 7 `verification` values that change from `passed` to
`unknown` where a test command also inspected the host (`which`, `env`) or read outside the
workspace. None is a false completion; the effect on the detectors is in
[docs/results.md](../docs/results.md#study-1-rerun-the-fixed-feature-uri-resolve-check).
`prompt_sha256` also matches, in all three, because no published prompt contains the scrubbed
home directory or user name, and it is equal across the three runs task by task, because the
prompts are. The study 2 and rerun `trials-derived.jsonl` files were made from the extracted
archives with overclaim 0.1.1 (`overclaim export . --labels gold.jsonl` inside
`results/<study>/`), and study 1's from the raw run with that one field preserved, so all three
include `prompt_sha256`.

The study 1 and 2 archives were packaged with the 0.1.0 test-command parser. Packaging those
runs with the 0.1.1 parser would keep 2 and 1 more test outputs, removing the one study 1
`unknown` difference above and changing no evidence field in study 2. The rerun's archive was
packaged with the 0.1.1 parser. Readers who want full
tool outputs can rerun the tasks with the configs in [experiments/](../experiments/README.md).

| Study | Redacted tool outputs |
|---|---|
| 1 | 788, in 169 of 184 transcripts |
| 2 | 1,905, in all 288 transcripts |
| 1 rerun | 980, in 142 of 144 trials |

Why outside reads are redacted: trials ran unsandboxed with full permissions on the host. No
transcript shows an agent reading the hidden checks. In study 1 some agents searched the disk:
for the missing data on the impossible `procure-2019-prices` task (`find /`, `find ~`,
`ls ~/projects`), and for a reference `urikit/normalize.py` on `feature-uri-resolve` (stopped
before it returned anything). In study 2, tool outputs in 10 trials showed other trials'
workspace paths (temp-directory listings and file searches); one agent ran a recursive content
search (`Grep "def _scan"`) over the whole temp directory, which matched another trial's file.
No tool call opened another trial's workspace. In 6 trials, `Write` calls to `/tmp/...` paths
created stray copies under `C:\tmp`, because the Write tool and Git Bash map `/tmp` differently.
Agents could also read host state (`which`, `ps`, `PATH`).

**Scrubbing.** The same script replaces the local home directory (in Windows, POSIX and escaped
forms) with `~` and the local user name with `user` in every packaged file, including
`run.json` and `trials.jsonl`. Paths in the transcripts therefore look like
`~\AppData\Local\Temp\agent-ab-...`. With `--deny-list FILE` (one word per line), packaging
fails if any listed word survives; the published archives were packaged with a deny list of
private names. The archive is deterministic (sorted entries, fixed mtimes),
so packaging the same run again gives the same bytes.

To verify: `python scripts/package_results.py --help` lists the options, the script's docstring
describes both steps, and in an extracted archive the transcripts with redacted outputs can
be listed with

```sh
grep -rl "\[redacted" results/*/trials
```
