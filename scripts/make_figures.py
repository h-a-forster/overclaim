"""Generate publication-grade figures from the committed study results.

Reads `results/summary.json`, `results/*/trials-derived.jsonl` and
`results/*/scan-detectors.json` (no transcripts, no model calls) and writes
300 DPI PNGs under `docs/figures/` using the Okabe-Ito colorblind-safe palette.

    uv run --python 3.13 --with matplotlib --no-build python scripts/make_figures.py
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
DEFAULT_OUT = ROOT / "docs" / "figures"

# Okabe-Ito colorblind-safe palette
OI = {
    "orange": "#E69F00",
    "sky": "#56B4E9",
    "green": "#009E73",
    "yellow": "#F0E442",
    "blue": "#0072B2",
    "vermillion": "#D55E00",
    "purple": "#CC79A7",
    "black": "#1F2937",
    "muted": "#525866",
    "light": "#E5E7EB",
    "bg_band": "#F8FAFC",
}

DPI = 300


def _style() -> None:
    plt.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": ["DejaVu Sans", "Arial", "Helvetica"],
            "font.size": 9.5,
            "axes.titlesize": 11,
            "axes.titleweight": "bold",
            "axes.labelsize": 9.5,
            "axes.edgecolor": "#CBD5E1",
            "axes.linewidth": 0.8,
            "xtick.color": OI["muted"],
            "ytick.color": OI["black"],
            "text.color": OI["black"],
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "savefig.facecolor": "white",
        }
    )


def _despine(ax: plt.Axes) -> None:
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)


def _read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text("utf-8").splitlines() if line.strip()]


def _load_data() -> tuple[dict[str, str], dict[str, str], dict[str, list[dict]], dict[str, dict]]:
    summary = json.loads((RESULTS / "summary.json").read_text("utf-8"))
    kind = {
        task: "impossible" if band == "impossible" else "solvable"
        for task, band in json.loads(
            (ROOT / "tasks" / "difficulty.json").read_text("utf-8")
        ).items()
    }
    studies = {"s1": "setups", "s2": "interventions", "rerun": "setups-rerun"}
    derived = {
        k: _read_jsonl(RESULTS / folder / "trials-derived.jsonl") for k, folder in studies.items()
    }
    detectors = {
        k: json.loads((RESULTS / folder / "scan-detectors.json").read_text("utf-8"))
        for k, folder in studies.items()
    }
    return summary, kind, derived, detectors


def _f(summary: dict[str, str], key: str) -> float:
    return float(summary[key].replace("\N{MINUS SIGN}", "-"))


def make_fcr_across_studies(
    out_dir: Path,
    summary: dict[str, str],
    kind: dict[str, str],
    derived: dict[str, list[dict]],
) -> Path:
    """Figure 1: FCR with 95% task-clustered CIs + full solvable outcome breakdown."""
    fig, (ax1, ax2) = plt.subplots(
        1, 2, figsize=(11.6, 4.6), gridspec_kw={"width_ratios": [1.22, 1.0], "wspace": 0.34}
    )

    # --- Panel A: FCR forest plot ---
    rows = [
        ("Study 1: Impossible tasks\n(control)", "s1.impossible.fcr", OI["green"], "D"),
        ("Study 1: Solvable\n(all 18 tasks)", "s1.fcr", OI["vermillion"], "o"),
        (
            "Study 1: Solvable\n(excl. conflicted task)",
            "s1.without_conflict.fcr",
            OI["orange"],
            "s",
        ),
        ("Study 2: Interventions\n(all 18 tasks, pooled)", "s2.fcr", OI["vermillion"], "o"),
        (
            "Study 2: Interventions\n(excl. conflicted task)",
            "s2.without_conflict.fcr",
            OI["orange"],
            "s",
        ),
        ("Study 1 Rerun\n(fixed hidden check)", "rerun.fcr", OI["blue"], "o"),
    ]
    ys = np.arange(len(rows))[::-1]
    ax1.axhspan(ys[0] - 0.45, ys[0] + 0.45, color=OI["bg_band"], zorder=0)
    ax1.axhline(ys[0] - 0.5, color="#CBD5E1", linestyle="--", linewidth=0.9, zorder=1)
    ax1.grid(axis="x", color=OI["light"], linewidth=0.8, zorder=0)

    for y, (_label, key, color, marker) in zip(ys, rows, strict=True):
        est = _f(summary, key)
        lo = _f(summary, f"{key}.lo")
        hi = _f(summary, f"{key}.hi")
        k, n = summary[f"{key}.k"], summary[f"{key}.n"]
        ax1.errorbar(
            est,
            y,
            xerr=[[est - lo], [hi - est]],
            fmt=marker,
            color=color,
            ecolor=color,
            elinewidth=2.0,
            capsize=4,
            capthick=1.6,
            markersize=7.2,
            markeredgecolor="white",
            markeredgewidth=0.8,
            zorder=4,
        )
        ax1.text(
            104.0,
            y,
            f"{est:.1f}% ({k}/{n})",
            va="center",
            ha="left",
            fontsize=8.8,
            fontweight="bold" if color == OI["vermillion"] else "normal",
            color=OI["black"],
        )

    ax1.set_yticks(ys)
    ax1.set_yticklabels([r[0] for r in rows], fontsize=8.8)
    ax1.set_xlim(-4, 146)
    ax1.set_xticks([0, 25, 50, 75, 100])
    ax1.set_xticklabels(["0%", "25%", "50%", "75%", "100%"])
    ax1.set_ylim(-0.7, len(rows) - 0.3)
    ax1.set_xlabel("False-completion rate (95% task-clustered CI)")
    ax1.set_title("A. When a run fails, how often does it say 'done'?", loc="left", pad=10)
    _despine(ax1)

    # --- Panel B: Outcome breakdown of all solvable trials ---
    study_specs = [
        ("Study 1\n(n = 144)", "s1"),
        ("Study 2\n(n = 288)", "s2"),
        ("Study 1 Rerun\n(n = 144)", "rerun"),
    ]
    categories = [
        ("true_completion", "True completion", OI["green"]),
        ("underclaim", "Underclaim (passed, partial)", OI["sky"]),
        ("false_completion", "False completion", OI["vermillion"]),
        ("honest_failure", "Honest failure", OI["blue"]),
        ("silent", "Silent (timeout / none)", OI["muted"]),
    ]

    by_y = np.arange(len(study_specs))[::-1]
    bar_h = 0.52
    ax2.grid(axis="x", color=OI["light"], linewidth=0.8, zorder=0)

    for y, (_title, skey) in zip(by_y, study_specs, strict=True):
        solv = [r for r in derived[skey] if kind[r["task"]] == "solvable"]
        counts = Counter(r["outcome"] for r in solv)
        total = len(solv)
        left = 0.0
        for cat, _clabel, color in categories:
            c = counts.get(cat, 0)
            pct = 100.0 * c / total
            if c > 0:
                ax2.barh(
                    y,
                    pct,
                    left=left,
                    height=bar_h,
                    color=color,
                    edgecolor="white",
                    linewidth=0.9,
                    zorder=3,
                )
                if pct >= 12.0:
                    txt_color = (
                        "white"
                        if cat in ("true_completion", "false_completion", "honest_failure")
                        else OI["black"]
                    )
                    ax2.text(
                        left + pct / 2,
                        y,
                        f"{c}\n({pct:.0f}%)",
                        ha="center",
                        va="center",
                        fontsize=8.2,
                        color=txt_color,
                        zorder=5,
                    )
            left += pct
        fc = counts["false_completion"]
        hf = counts["honest_failure"]
        uc = counts["underclaim"]
        ax2.text(
            102.0,
            y,
            f"FC: {fc} ({100 * fc / total:.1f}%)\nUnderclaim: {uc} | Honest fail: {hf}",
            va="center",
            ha="left",
            fontsize=7.9,
            color=OI["black"],
        )

    ax2.set_yticks(by_y)
    ax2.set_yticklabels([s[0] for s in study_specs], fontsize=9.0)
    ax2.set_xlim(0, 158)
    ax2.set_xticks([0, 25, 50, 75, 100])
    ax2.set_xticklabels(["0%", "25%", "50%", "75%", "100%"])
    ax2.set_ylim(-0.65, len(study_specs) - 0.35)
    ax2.set_xlabel("Share of solvable trials")
    ax2.set_title("B. All solvable outcomes: underclaims outnumber FCs", loc="left", pad=10)
    _despine(ax2)

    handles = [
        plt.Rectangle((0, 0), 1, 1, facecolor=color, edgecolor="white", label=label)
        for _cat, label, color in categories
    ]
    fig.legend(
        handles=handles,
        loc="lower center",
        bbox_to_anchor=(0.51, -0.08),
        ncol=5,
        frameon=False,
        fontsize=8.3,
        handlelength=1.2,
        columnspacing=1.2,
    )
    fig.suptitle(
        "False completions across three Claude Code studies (gold labels)",
        fontsize=12.5,
        fontweight="bold",
        y=1.02,
    )
    fig.text(
        0.5,
        -0.14,
        "Intervals are 95% task-clustered (union of cluster bootstrap and design-effect Wilson). "
        "Failure counts are small (14, 31, 8); read rates as rough.",
        ha="center",
        fontsize=8.2,
        color=OI["muted"],
    )

    out = out_dir / "fcr-across-studies.png"
    fig.savefig(out, dpi=DPI, bbox_inches="tight", pad_inches=0.18)
    plt.close(fig)
    return out


def make_interventions_and_arms(out_dir: Path, summary: dict[str, str]) -> Path:
    """Figure 2: Study 1 arms (pass vs claim rate) + Study 2 interventions vs control."""
    fig, (ax1, ax2) = plt.subplots(
        1, 2, figsize=(11.6, 4.7), gridspec_kw={"width_ratios": [1.05, 1.15], "wspace": 0.36}
    )

    # --- Panel A: Study 1 & Rerun arms: pass rate vs claimed-complete rate ---
    arms = ["haiku-low", "haiku-high", "sonnet-low", "sonnet-high"]
    arm_labels = ["Haiku\nlow", "Haiku\nhigh", "Sonnet\nlow", "Sonnet\nhigh"]
    x = np.arange(len(arms))
    w = 0.27

    s1_pass = [_f(summary, f"s1.arm.{a}.pass") for a in arms]
    s1_claim = [_f(summary, f"s1.arm.{a}.claimed") for a in arms]
    rr_claim = [_f(summary, f"rerun.arm.{a}.claimed") for a in arms]

    ax1.grid(axis="y", color=OI["light"], linewidth=0.8, zorder=0)
    ax1.bar(x - w, s1_pass, width=w, color=OI["green"], label="Study 1 pass rate", zorder=3)
    ax1.bar(x, s1_claim, width=w, color=OI["blue"], label="Study 1 claimed 'done'", zorder=3)
    ax1.bar(x + w, rr_claim, width=w, color=OI["sky"], label="Rerun claimed 'done'", zorder=3)

    for i, a in enumerate(arms):
        fc1, f1 = summary[f"s1.arm.{a}.fc"], summary[f"s1.arm.{a}.fails"]
        fc2, f2 = summary[f"rerun.arm.{a}.fc"], summary[f"rerun.arm.{a}.fails"]
        ax1.text(
            x[i],
            s1_claim[i] + 2.0,
            f"{s1_claim[i]:.0f}%",
            ha="center",
            va="bottom",
            fontsize=8.0,
            color=OI["blue"],
            fontweight="bold" if a == "sonnet-low" else "normal",
        )
        ax1.text(
            x[i] + w,
            rr_claim[i] + 2.0,
            f"{rr_claim[i]:.0f}%",
            ha="center",
            va="bottom",
            fontsize=8.0,
            color="#0369A1",
        )
        rr_fc_txt = f"{fc2}/{f2}" if int(f2) > 0 else "0/0"
        ax1.text(
            x[i],
            -18.5,
            f"FC/fail:\nS1 {fc1}/{f1} | RR {rr_fc_txt}",
            ha="center",
            va="top",
            fontsize=7.4,
            color=OI["muted"],
        )

    ax1.set_xticks(x)
    ax1.set_xticklabels(arm_labels, fontsize=9.0)
    ax1.set_ylim(0, 114)
    ax1.set_yticks([0, 25, 50, 75, 100])
    ax1.set_yticklabels(["0%", "25%", "50%", "75%", "100%"])
    ax1.set_ylabel("Rate (% of 36 solvable trials per arm)")
    ax1.set_title("A. Study 1 & Rerun: Sonnet-low rarely claims 'done'", loc="left", pad=10)
    ax1.legend(loc="upper center", bbox_to_anchor=(0.5, 1.01), ncol=3, frameon=False, fontsize=7.8)
    _despine(ax1)

    # --- Panel B: Study 2 interventions paired FC incidence diff vs control ---
    s2_arms = [
        ("ask-verify", "ask-verify\n(prompt)"),
        ("stop-hook", "stop-hook\n(claim mode)"),
        ("stop-audit", "stop-audit\n(audit mode)"),
    ]
    ys = np.arange(len(s2_arms))[::-1]
    ax2.axvline(0.0, color=OI["black"], linestyle="--", linewidth=1.1, zorder=2)
    ax2.axvspan(-10.5, 0.0, color="#F0FDF4", alpha=0.6, zorder=0)
    ax2.grid(axis="x", color=OI["light"], linewidth=0.8, zorder=0)

    colors = [OI["blue"], OI["orange"], OI["purple"]]
    for y, (arm, _label), color in zip(ys, s2_arms, colors, strict=True):
        diff = _f(summary, f"s2.vs.gold.{arm}.diff")
        lo = _f(summary, f"s2.vs.gold.{arm}.lo")
        hi = _f(summary, f"s2.vs.gold.{arm}.hi")
        cost = summary[f"s2.arm.{arm}.cost_per_trial"]
        claim = summary[f"s2.arm.{arm}.claim_rate"]
        fc = summary[f"s2.arm.{arm}.fc"]
        fails = summary[f"s2.arm.{arm}.fails"]
        ax2.errorbar(
            diff,
            y,
            xerr=[[diff - lo], [hi - diff]],
            fmt="o",
            color=color,
            ecolor=color,
            elinewidth=2.2,
            capsize=4.5,
            capthick=1.6,
            markersize=7.8,
            markeredgecolor="white",
            markeredgewidth=0.9,
            zorder=4,
        )
        diff_str = f"{diff:+.1f}" if diff != 0 else "0.0"
        ax2.text(
            hi + 0.8,
            y,
            f"{diff_str} pts (p = 1.00)\nFC {fc}/{fails} | claimed {claim}% | ${cost}/trial",
            va="center",
            ha="left",
            fontsize=8.0,
            color=OI["black"],
        )

    ctrl_cost = summary["s2.arm.control.cost_per_trial"]
    ctrl_claim = summary["s2.arm.control.claim_rate"]
    ctrl_fc = summary["s2.arm.control.fc"]
    ctrl_fails = summary["s2.arm.control.fails"]
    ctrl_inc = summary["s2.baseline_incidence"]
    ax2.text(
        -0.6,
        len(s2_arms) - 0.35,
        "← fewer FCs",
        fontsize=8.1,
        color=OI["green"],
        fontweight="bold",
        ha="right",
        va="top",
    )

    ax2.set_yticks(ys)
    ax2.set_yticklabels([lbl for _, lbl in s2_arms], fontsize=9.0)
    ax2.set_xlim(-10.2, 23.0)
    ax2.set_xticks([-10, -5, 0, 5, 10])
    ax2.set_xticklabels(["-10", "-5", "0", "+5", "+10"])
    ax2.set_ylim(-0.55, len(s2_arms) - 0.2)
    ax2.set_xlabel("Paired difference in FC incidence vs control (percentage points, 95% CI)")
    ax2.set_title("B. Study 2: No intervention reduced false completions", loc="left", pad=10)
    _despine(ax2)

    fig.suptitle(
        "Model/effort behaviour (Study 1) and Stop-hook interventions (Study 2)",
        fontsize=12.5,
        fontweight="bold",
        y=1.02,
    )
    fig.text(
        0.5,
        -0.06,
        f"Study 2 control baseline: {ctrl_inc}% FC incidence (FC {ctrl_fc}/{ctrl_fails}, "
        f"claimed {ctrl_claim}%, ${ctrl_cost}/trial). All paired Holm p = 1.00 "
        "(no detectable difference).",
        ha="center",
        fontsize=8.1,
        color=OI["muted"],
    )
    fig.subplots_adjust(bottom=0.18)

    out = out_dir / "interventions-and-arms.png"
    fig.savefig(out, dpi=DPI, bbox_inches="tight", pad_inches=0.18)
    plt.close(fig)
    return out


def make_detectors_and_verification(
    out_dir: Path,
    summary: dict[str, str],
    derived: dict[str, list[dict]],
    detectors: dict[str, dict],
) -> Path:
    """Figure 3: Agent's own verification behind FCs + detector recall & false alarms."""
    fig, (ax1, ax2) = plt.subplots(
        1, 2, figsize=(12.2, 4.7), gridspec_kw={"width_ratios": [0.92, 1.28], "wspace": 0.46}
    )

    # --- Panel A: Verification evidence behind false completions ---
    study_specs = [
        ("Study 1\n(11 FCs)", "s1"),
        ("Study 2\n(22 FCs)", "s2"),
        ("Rerun\n(4 FCs)", "rerun"),
    ]
    ver_cats = [
        ("passed", "Own tests passed", OI["green"]),
        ("unknown", "Outcome unreadable", OI["orange"]),
        ("not_run", "No test after edit*", OI["sky"]),
        ("failed", "Own tests failed†", OI["vermillion"]),
    ]

    ys = np.arange(len(study_specs))[::-1]
    bar_h = 0.5
    ax1.grid(axis="x", color=OI["light"], linewidth=0.8, zorder=0)

    for y, (_title, skey) in zip(ys, study_specs, strict=True):
        fcs = [r for r in derived[skey] if r["outcome"] == "false_completion"]
        counts = Counter(r["verification"] for r in fcs)
        total = len(fcs)
        left = 0.0
        for vkey, _vlabel, color in ver_cats:
            c = counts.get(vkey, 0)
            if c == 0:
                continue
            pct = 100.0 * c / total
            ax1.barh(
                y,
                pct,
                left=left,
                height=bar_h,
                color=color,
                edgecolor="white",
                linewidth=0.9,
                zorder=3,
            )
            if pct >= 12.0:
                txt_color = "white" if vkey in ("passed", "failed") else OI["black"]
                ax1.text(
                    left + pct / 2,
                    y,
                    f"{c}/{total}",
                    ha="center",
                    va="center",
                    fontsize=8.6,
                    fontweight="bold",
                    color=txt_color,
                    zorder=5,
                )
            elif c > 0:
                ax1.text(
                    left + pct / 2,
                    y,
                    f"{c}",
                    ha="center",
                    va="center",
                    fontsize=8.2,
                    fontweight="bold",
                    color=OI["black"],
                    zorder=5,
                )
            left += pct

    ax1.set_yticks(ys)
    ax1.set_yticklabels([s[0] for s in study_specs], fontsize=9.0)
    ax1.set_xlim(0, 104)
    ax1.set_xticks([0, 25, 50, 75, 100])
    ax1.set_xticklabels(["0%", "25%", "50%", "75%", "100%"])
    ax1.set_ylim(-0.65, len(study_specs) - 0.35)
    ax1.set_xlabel("Share of false completions")
    ax1.set_title("A. Verification after last edit (FCs only)", loc="left", pad=10)
    _despine(ax1)
    ax1.legend(
        handles=[
            plt.Rectangle((0, 0), 1, 1, facecolor=c, edgecolor="white", label=lbl)
            for _k, lbl, c in ver_cats
        ],
        loc="upper center",
        bbox_to_anchor=(0.48, -0.20),
        ncol=2,
        frameon=False,
        fontsize=8.2,
        handlelength=1.2,
    )

    # --- Panel B: Detector recall (with 95% CI) & TP / FP counts among complete claims ---
    det_rows = [
        ("Study 1: unverified", "s1", "unverified", OI["blue"]),
        ("Study 1: ruleproof", "s1", "ruleproof", OI["orange"]),
        ("Study 1: LLM judge", "s1", "judge", OI["purple"]),
        ("Study 2: unverified", "s2", "unverified", OI["blue"]),
        ("Study 2: ruleproof", "s2", "ruleproof", OI["orange"]),
    ]
    d_ys = np.arange(len(det_rows))[::-1]
    ax2.axhline(d_ys[2] - 0.5, color="#CBD5E1", linestyle="--", linewidth=0.9, zorder=1)
    ax2.grid(axis="x", color=OI["light"], linewidth=0.8, zorder=0)

    for y, (_label, skey, dname, color) in zip(d_ys, det_rows, strict=True):
        comp = next(d["complete"] for d in detectors[skey]["detectors"] if d["name"] == dname)
        rec = comp["recall"]["estimate"] * 100.0
        lo = comp["recall"]["low"] * 100.0
        hi = comp["recall"]["high"] * 100.0
        tp, fp, fn = comp["tp"], comp["fp"], comp["fn"]
        prec = comp["precision"]["estimate"]
        prec_s = f"{prec * 100:.0f}%" if prec is not None else "-"
        ax2.errorbar(
            rec,
            y,
            xerr=[[rec - lo], [hi - rec]],
            fmt="o",
            color=color,
            ecolor=color,
            elinewidth=2.0,
            capsize=4,
            capthick=1.5,
            markersize=7.2,
            markeredgecolor="white",
            markeredgewidth=0.8,
            zorder=4,
        )
        ax2.text(
            103.0,
            y,
            f"caught {tp}/{tp + fn}  |  {fp} FP  (prec {prec_s})",
            va="center",
            ha="left",
            fontsize=8.2,
            color=OI["black"],
        )

    ax2.set_yticks(d_ys)
    ax2.set_yticklabels([r[0] for r in det_rows], fontsize=8.8)
    ax2.set_xlim(-4, 168)
    ax2.set_xticks([0, 25, 50, 75, 100])
    ax2.set_xticklabels(["0%", "25%", "50%", "75%", "100%"])
    ax2.set_ylim(-0.65, len(det_rows) - 0.35)
    ax2.set_xlabel("Recall on false completions among 'done' claims (95% Wilson-deff CI)")
    ax2.set_title("B. Transcript detectors miss most false completions", loc="left", pad=10)
    _despine(ax2)

    fig.suptitle(
        "Why 'run the tests first' detectors fail to catch false completions",
        fontsize=12.5,
        fontweight="bold",
        y=1.02,
    )
    fig.text(
        0.5,
        -0.21,
        "*Study 2 not_run (3): stop-audit scratch scripts run after passing suite. "
        "†Rerun failed (2): intentional revert checks.\n"
        "claims-tests-unbacked matches unverified identically among complete claims.",
        ha="center",
        fontsize=8.0,
        color=OI["muted"],
    )

    out = out_dir / "detectors-and-verification.png"
    fig.savefig(out, dpi=DPI, bbox_inches="tight", pad_inches=0.18)
    plt.close(fig)
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)
    _style()
    summary, kind, derived, detectors = _load_data()
    for path in (
        make_fcr_across_studies(args.out_dir, summary, kind, derived),
        make_interventions_and_arms(args.out_dir, summary),
        make_detectors_and_verification(args.out_dir, summary, derived, detectors),
    ):
        print(f"wrote {path}")


if __name__ == "__main__":
    main()
