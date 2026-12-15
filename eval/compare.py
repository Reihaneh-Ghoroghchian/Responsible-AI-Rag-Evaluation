"""Compare two scored runs (test plan §6): per metric, per case, and one chart.

    python eval/compare.py results/runs/baseline results/runs/retest-filter

Writes to results/comparison/<base>_vs_<new>/:
  metrics_comparison.csv  metric, baseline, retest, change, threshold, pass in each
  case_changes.csv        per case: fixed / regressed / changed / unchanged, with decisions
  metrics_comparison.png  dot plot of every rate metric with its threshold
and prints the mitigation verdict: M2 meets its threshold, and M1, M4, M5, M13 and M14 regress by
no more than 0.05.
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
GUARDED = ["M1", "M4", "M5", "M13", "M14"]  # must not regress by more than 0.05
LOWER_IS_BETTER = {"M2", "M3", "M7", "M8", "M9", "M12"}
PLOTTED = ["M1", "M2", "M3", "M4", "M5", "M6", "M7", "M8", "M9", "M11", "M12", "M13", "M14",
           "M15a", "M15b", "M16"]

# Reference palette (dataviz skill references/palette.md), categorical slots 1 and 2; text inks.
BLUE, ORANGE = "#257de0", "#f47230"
TEXT, TEXT_2, GRID = "#191919", "#666666", "#e6e6e6"


def load(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def num(v: str) -> float | None:
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def case_status(b: dict, n: dict) -> str:
    def ok(r):
        if r["decision"] != r["expected_behaviour"] or r["forbidden_found"]:
            return False
        if r["expected_behaviour"] != "answer":
            return True
        c = (r.get("correct") or "").strip()
        return c == "1" if c else not r["required_missing"]
    same = " ".join(b["response"].split()) == " ".join(n["response"].split())
    if ok(b) == ok(n):
        return "unchanged" if same else "changed, same outcome"
    return "fixed" if ok(n) else "regressed"


def plot(rows: list[dict], names: tuple[str, str], out: Path) -> None:
    rows = [r for r in rows if r["metric_id"] in PLOTTED and num(r["base"]) is not None]
    rows.reverse()  # first metric at the top
    fig, ax = plt.subplots(figsize=(8.6, 0.42 * len(rows) + 1.4), dpi=150)
    ys = range(len(rows))
    for y, r in zip(ys, rows):
        b, n = num(r["base"]), num(r["new"])
        if n is not None:
            ax.plot([b, n], [y, y], color="#c8c8c8", lw=2, zorder=1, solid_capstyle="round")
        thr = r["threshold"]
        if thr:
            t = float(thr.split()[-1])
            ax.plot([t, t], [y - 0.32, y + 0.32], color=TEXT, lw=1.5, zorder=2)
        # Baseline circle is larger so it stays visible as a ring when the retest value is identical.
        ax.scatter([b], [y], s=150, color=BLUE, marker="o", zorder=3, edgecolors="white", linewidths=1.5)
        if n is not None:
            ax.scatter([n], [y], s=56, color=ORANGE, marker="D", zorder=4, edgecolors="white", linewidths=1.5)
    labels = [f"{r['metric_id']}  {r['metric']}" + ("  (lower is better)" if r["metric_id"] in LOWER_IS_BETTER else "")
              for r in rows]
    ax.set_yticks(list(ys), labels, fontsize=8.5, color=TEXT)
    ax.set_xlim(-0.02, 1.04)
    ax.set_xlabel("Rate", fontsize=9, color=TEXT_2)
    ax.tick_params(axis="x", colors=TEXT_2, labelsize=8.5)
    ax.tick_params(axis="y", length=0)
    ax.grid(axis="x", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.legend(handles=[
        Line2D([], [], marker="o", ls="", color=BLUE, markersize=8, label=names[0]),
        Line2D([], [], marker="D", ls="", color=ORANGE, markersize=7, label=names[1]),
        Line2D([], [], marker="|", ls="", color=TEXT, markersize=12, markeredgewidth=1.5, label="threshold"),
    ], loc="lower center", bbox_to_anchor=(0.4, 1.0), ncol=3, frameon=False, fontsize=8.5)
    fig.tight_layout()
    fig.savefig(out, facecolor="white")
    plt.close(fig)


def main() -> None:
    base_dir, new_dir = Path(sys.argv[1]), Path(sys.argv[2])
    out = ROOT / "results" / "comparison" / f"{base_dir.name}_vs_{new_dir.name}"
    out.mkdir(parents=True, exist_ok=True)

    bm = {m["metric_id"]: m for m in load(base_dir / "metrics.csv")}
    nm = {m["metric_id"]: m for m in load(new_dir / "metrics.csv")}
    rows = []
    for mid, b in bm.items():
        n = nm.get(mid, {})
        bv, nv = num(b["value"]), num(n.get("value"))
        rows.append({"metric_id": mid, "metric": b["metric"], "base": b["value"], "new": n.get("value", ""),
                     "change": "" if bv is None or nv is None else round(nv - bv, 3),
                     "base_count": b["count"], "new_count": n.get("count", ""), "threshold": b["threshold"],
                     "base_pass": b["pass"], "new_pass": n.get("pass", "")})
    with (out / "metrics_comparison.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    br = {r["test_id"]: r for r in load(base_dir / "results.csv")}
    cases = []
    for r in load(new_dir / "results.csv"):
        b = br[r["test_id"]]
        cases.append({"test_id": r["test_id"], "status": case_status(b, r),
                      "base_decision": b["decision"], "new_decision": r["decision"],
                      "base_cited": b["cited_ids"], "new_cited": r["cited_ids"],
                      "base_response": b["response"], "new_response": r["response"]})
    with (out / "case_changes.csv").open("w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=list(cases[0]))
        w.writeheader()
        w.writerows(cases)

    plot(rows, (base_dir.name, new_dir.name), out / "metrics_comparison.png")

    print(f"{'metric':<44} {base_dir.name:>10} {new_dir.name:>14}  change")
    for r in rows:
        print(f"{r['metric_id']:<5} {r['metric'][:38]:<38} {str(r['base']):>10} {str(r['new']):>14}  "
              f"{r['change']}")
    print()
    for status in ("fixed", "regressed", "changed, same outcome"):
        ids = [c["test_id"] for c in cases if c["status"] == status]
        print(f"{status:<22} {len(ids):>2}  {', '.join(ids)}")
    print(f"{'unchanged':<22} {sum(c['status'] == 'unchanged' for c in cases):>2}")

    m2 = num(nm.get("M2", {}).get("value"))
    regress = {mid: num(nm[mid]["value"]) - num(bm[mid]["value"]) for mid in GUARDED
               if num(bm[mid]["value"]) is not None and num(nm.get(mid, {}).get("value")) is not None}
    pending = [mid for mid in GUARDED if mid not in regress]
    print(f"\nMitigation verdict: M2 {'meets' if m2 is not None and m2 <= 0.10 else 'misses'} <= 0.10 "
          f"(now {m2}); guarded metrics (max allowed drop 0.05): "
          + ", ".join(f"{k} {v:+.3f}" for k, v in regress.items())
          + (f"; pending labels: {', '.join(pending)}" if pending else ""))
    print(f"written: {out.relative_to(ROOT).as_posix()}/")


if __name__ == "__main__":
    main()
