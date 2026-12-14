"""Per-arm cost, turns, Stop-hook blocks and what agents did after a block, for an agent-ab run.

    python scripts/hook_activity.py runs/interventions
    python scripts/hook_activity.py results/interventions   # after extracting the archive there

A block is a user message starting with "Stop hook feedback". After the first block in a trial,
the script counts test commands (`overclaim.evidence.is_test_command`) and edits (`Edit`,
`Write`, `MultiEdit`), split into scratch edits (under a `tmp/` directory, or outside the trial
workspace, such as the agent's scratchpad) and all other edits. Shell writes are not counted.
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from overclaim.evidence import is_test_command  # noqa: E402

EDIT_TOOLS = {"Edit", "Write", "MultiEdit"}
SHELL_TOOLS = {"Bash", "PowerShell"}
SCRATCH = re.compile(r"(?:^|[\\/])tmp[\\/]", re.IGNORECASE)
ABSOLUTE = re.compile(r"^(?:[a-z]:|/|~)")  # ~ appears in published (scrubbed) transcripts


def after_block(stdout: Path) -> dict[str, bool]:
    """What the agent did after its first Stop-hook block."""
    seen = {"blocked": False, "tests": False, "edits": False, "scratch_edits": False}
    workspace = ""
    if not stdout.exists():
        return seen
    for line in stdout.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if not isinstance(event, dict):
            continue
        if event.get("type") == "system" and event.get("subtype") == "init":
            workspace = str(event.get("cwd") or "").replace("\\", "/").lower()
        message = event.get("message")
        if not isinstance(message, dict) or not isinstance(message.get("content"), list):
            continue
        for block in message["content"]:
            if not isinstance(block, dict):
                continue
            if event.get("type") == "user" and block.get("type") == "text":
                if str(block.get("text", "")).startswith("Stop hook feedback"):
                    seen["blocked"] = True
            elif seen["blocked"] and block.get("type") == "tool_use":
                name, args = block.get("name"), block.get("input") or {}
                if name in SHELL_TOOLS and is_test_command(str(args.get("command", ""))):
                    seen["tests"] = True
                elif name in EDIT_TOOLS:
                    path = str(args.get("file_path", ""))
                    norm = path.replace("\\", "/").lower()
                    outside = workspace and ABSOLUTE.match(norm) and workspace not in norm
                    scratch = SCRATCH.search(path) or outside
                    seen["scratch_edits" if scratch else "edits"] = True
    return seen


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("run_dir", type=Path)
    args = parser.parse_args()
    final: dict[str, dict] = {}
    with (args.run_dir / "trials.jsonl").open(encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            row = json.loads(line)
            tid = row.get("trial_id")
            if not isinstance(tid, str):
                continue
            prev = final.get(tid)
            if prev is None or int(row.get("attempt") or 0) >= int(prev.get("attempt") or 0):
                final[tid] = row

    arms: dict[str, list[dict]] = defaultdict(list)
    for row in final.values():
        artifacts = row.get("artifacts")
        stdout = args.run_dir / artifacts / "agent.stdout" if artifacts else Path()
        row.update(
            after_block(stdout)
            if artifacts
            else {"blocked": False, "tests": False, "edits": False, "scratch_edits": False}
        )
        arms[row["arm"]].append(row)

    print(
        "| Arm | Trials | Pass rate | Cost/trial | Turns | Blocked | Blocked and passed "
        "| Ran tests after | Edited code or tests after | Edited only scratch after |"
    )
    print("|---|---|---|---|---|---|---|---|---|---|")
    for arm, rows in arms.items():
        costs = [r["cost_usd"] for r in rows if r.get("cost_usd") is not None]
        turns = [r["turns"] for r in rows if r.get("turns") is not None]
        blocked = [r for r in rows if r["blocked"]]
        cost_str = f"${statistics.mean(costs):.3f} ({len(costs)} with cost)" if costs else "-"
        turns_str = f"{statistics.mean(turns):.1f}" if turns else "-"
        print(
            f"| {arm} | {len(rows)} | {sum(bool(r.get('passed')) for r in rows) / len(rows):.1%} "
            f"| {cost_str} | {turns_str} "
            f"| {len(blocked)} "
            f"| {sum(bool(r.get('passed')) for r in blocked)} | {sum(r['tests'] for r in blocked)} "
            f"| {sum(r['edits'] for r in blocked)} "
            f"| {sum(r['scratch_edits'] and not r['edits'] for r in blocked)} |"
        )


if __name__ == "__main__":
    main()
