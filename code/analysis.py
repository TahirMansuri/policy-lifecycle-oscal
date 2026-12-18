"""Turn raw result files into the paper's figures and a numbers file.
Every number quoted in the manuscript comes from results_summary.json."""
import json, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

R, F = sys.argv[1], sys.argv[2]
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
INK, INK2, GRID = "#191919", "#666666", "#e5e5e5"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": INK2,
                     "axes.labelcolor": INK, "xtick.color": INK2, "ytick.color": INK2,
                     "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6})
rng = np.random.default_rng(0)
summary = {}

# ---------------- E2 gap detection ----------------
g = json.load(open(f"{R}/results_gaps.json"))
rows = g["rows"]
summary["baseline_controls"] = g["baseline_controls"]


def pooled(sel):
    tp = sum(r["tp"] for r in sel); fp = sum(r["fp"] for r in sel); fn = sum(r["fn"] for r in sel)
    p = tp / (tp + fp) if tp + fp else 1.0
    rc = tp / (tp + fn) if tp + fn else 1.0
    f = 2 * p * rc / (p + rc) if p + rc else 0.0
    return p, rc, f


def boot(sel, B=2000):
    seeds = sorted({r["seed"] for r in sel})
    by = {s: [r for r in sel if r["seed"] == s] for s in seeds}
    vals = []
    for _ in range(B):
        pick = rng.choice(seeds, len(seeds))
        vals.append(pooled([r for s in pick for r in by[s]]))
    v = np.array(vals)
    return np.percentile(v, 2.5, axis=0), np.percentile(v, 97.5, axis=0)


INT = [30, 90, 180, 365]
e2 = {}
for ch in (0.5, 1.0, 2.0):
    for reg in ("doc", "pub"):
        for k in INT:
            sel = [r for r in rows if r["churn"] == ch and r["register"] == reg and r["interval"] == k]
            p, rc, f = pooled(sel)
            lo, hi = boot(sel)
            e2[f"{ch}_{reg}_{k}"] = dict(precision=p, recall=rc, f1=f,
                                         f1_lo=lo[2], f1_hi=hi[2], rec_lo=lo[1], rec_hi=hi[1])
    sel = [r for r in rows if r["churn"] == ch and r["register"] == "pub" and r["interval"] == 30]
    e2[f"{ch}_episodes"] = float(np.mean([r["episodes"] for r in sel]))
    e2[f"{ch}_episode_days"] = float(np.mean([r["mean_episode_days"] for r in sel]))
    e2[f"{ch}_gap_control_days"] = float(np.mean([r["gap_control_days"] for r in sel]))
    e2[f"{ch}_gap_share"] = e2[f"{ch}_gap_control_days"] / (g["baseline_controls"] * (1460 - 365))
    e2[f"{ch}_policies_total"] = float(np.mean([r["policies_total"] for r in sel]))
summary["e2"] = e2
summary["e2_seeds"] = len({r["seed"] for r in rows})

fig, axes = plt.subplots(1, 3, figsize=(7.2, 2.5), sharey=True)
for ax, ch in zip(axes, (0.5, 1.0, 2.0)):
    for reg, col, mk, name in (("pub", BLUE, "o", "Published register"),
                                ("doc", ORANGE, "s", "Document register")):
        y = [e2[f"{ch}_{reg}_{k}"]["f1"] for k in INT]
        lo = [e2[f"{ch}_{reg}_{k}"]["f1_lo"] for k in INT]
        hi = [e2[f"{ch}_{reg}_{k}"]["f1_hi"] for k in INT]
        ax.fill_between(INT, lo, hi, color=col, alpha=0.15, lw=0)
        ax.plot(INT, y, color=col, lw=2, marker=mk, ms=5, label=name)
    ax.axhline(1.0, color=INK, lw=1.2, ls="--")
    ax.set_xticks(INT); ax.set_xlabel("Snapshot interval (days)")
    ax.set_title(f"Churn ×{ch:g}", fontsize=9, color=INK)
    ax.set_ylim(0, 1.05)
axes[0].set_ylabel("Gap-detection F1")
axes[0].text(370, 0.97, "Live lifecycle-aware query = 1.0", ha="right", va="top", fontsize=7.5, color=INK)
axes[2].legend(loc="upper right", fontsize=7.5, frameon=False, bbox_to_anchor=(1.0, 0.9))
fig.tight_layout()
fig.savefig(f"{F}/gaps_f1.pdf"); fig.savefig(f"{F}/gaps_f1.png", dpi=160)

# ---------------- E1 / conformance ----------------
t = json.load(open(f"{R}/results_tlc.json"))
c = json.load(open(f"{R}/results_conformance.json"))
summary["tlc_runs"] = t["runs"]
summary["tlc_matrix"] = t["matrix"]
summary["conformance"] = c

# ---------------- E3 scale ----------------
s = json.load(open(f"{R}/results_scale.json"))
summary["scale"] = s
fig, axes = plt.subplots(1, 3, figsize=(7.2, 2.5), sharey=True)
N = [r["assets"] for r in s]
for ax, q, title in zip(axes, ("Q1", "Q2", "Q3"),
                        ("Q1 control trace", "Q2 policy effectiveness", "Q3 coverage-gap report")):
    ax.plot(N, [r[f"{q}_doc_median_ms"] for r in s], color=ORANGE, lw=2, marker="s", ms=5,
            label="Scan of OSCAL AR documents")
    ax.plot(N, [r[f"{q}_sql_median_ms"] for r in s], color=BLUE, lw=2, marker="o", ms=5,
            label="Lifecycle-aware index")
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xticks(N); ax.set_xticklabels(["1k", "10k", "100k"])
    ax.set_xlabel("Assets"); ax.set_title(title, fontsize=9, color=INK)
axes[0].set_ylabel("Median latency (ms, log)")
h, l = axes[0].get_legend_handles_labels()
fig.legend(h, l, loc="upper center", ncol=2, fontsize=8, frameon=False)
fig.tight_layout(rect=(0, 0, 1, 0.9))
fig.savefig(f"{F}/scale.pdf"); fig.savefig(f"{F}/scale.png", dpi=160)

json.dump(summary, open(f"{R}/results_summary.json", "w"), indent=1, default=float)
for k in ("1.0_pub_30", "1.0_pub_90", "1.0_pub_365", "1.0_doc_30", "1.0_doc_365"):
    print(k, {a: round(b, 3) for a, b in e2[k].items()})
for ch in (0.5, 1.0, 2.0):
    print(ch, round(e2[f"{ch}_episodes"], 1), round(e2[f"{ch}_episode_days"], 1),
          round(100 * e2[f"{ch}_gap_share"], 2), e2[f"{ch}_policies_total"])
