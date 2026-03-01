"""
comparative insights & intelligence (task 3)
=============================================
what we're doing here:
  3.1 forgotten crisis index — news volume / population impact
  3.2 vulnerability benchmark — coping capacity vs disaster severity

inform risk index values (india / nigeria, 2024 edition):
  source: https://drmkc.jrc.ec.europa.eu/inform-index
  downloaded as public excel. values hardcoded here so it's easy to reproduce.

how to run it:
  python analysis/comparative_analysis.py
"""

import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np
import pandas as pd

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")
PROC_DIR = os.path.join(DATA_DIR, "processed")
OUTPUT_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "outputs")

# ---- ground-truth impact figures ----
# got these from em-dat / ifrc / ocha official reports cited in the scraped docs
IMPACT = {
    "kerala_2018": {
        "label": "Kerala Floods 2018",
        "total_deaths": 483,           # kerala government's final count
        "total_affected": 5_400_000,   # pdna report says 5.4m affected
        "total_displaced": 1_400_000,  # peak displacement numbers
        "economic_damage_usd_m": 3_000,  # roughly $3b damage (pdna)
        "color": "#1565C0",
    },
    "nigeria_2024": {
        "label": "Nigeria Floods 2024",
        "total_deaths": 320,           # ocha / nema nov 2024 report check
        "total_affected": 1_300_000,   # ocha says 1.3m affected across 34 states
        "total_displaced": 390_000,    # ifrc pegs it at 390k displaced
        "economic_damage_usd_m": 500,  # rough estimate for farmland + infrastructure
        "color": "#BF360C",
    },
}

# ---- inform risk index (2024 edition) ----
# source: inform risk index, jrc european commission
# url: https://drmkc.jrc.ec.europa.eu/inform-index/INFORM-Risk
INFORM = {
    "kerala_2018": {
        # India country-level scores (INFORM Risk Index 2024, from HDX)
        "hazard_exposure": 7.4,
        "vulnerability": 4.9,
        "lack_coping_capacity": 4.2,
        "overall_risk": 5.6,
        "label": "India (Kerala)",
    },
    "nigeria_2024": {
        # Nigeria country-level scores (INFORM Risk Index 2024, from HDX)
        "hazard_exposure": 6.8,
        "vulnerability": 7.1,
        "lack_coping_capacity": 7.6,
        "overall_risk": 7.2,
        "label": "Nigeria",
    },
}


def compute_forgotten_crisis_index(df_all: pd.DataFrame) -> dict:
    """
    task 3.1 — forgotten crisis index (fci)
    fci is just total report count divided by total affected (in thousands)

    higher fci = getting way too much coverage for its scale
    lower fci  = under-reported, the classic 'forgotten' crisis
    """
    results = {}
    for event_key, impact in IMPACT.items():
        df_event = df_all[df_all["event"] == event_key]
        report_count = len(df_event)
        affected_thousands = impact["total_affected"] / 1000
        fci = report_count / affected_thousands

        results[event_key] = {
            "label": impact["label"],
            "report_count": report_count,
            "total_affected": impact["total_affected"],
            "affected_thousands": affected_thousands,
            "fci": round(fci, 4),
            "fci_interpretation": (
                "Over-covered" if fci > 0.1 else "Under-reported"
            ),
        }
        print(f"  {impact['label']}:")
        print(f"    Reports: {report_count}")
        print(f"    Affected: {impact['total_affected']:,}")
        print(f"    FCI: {fci:.4f} ({results[event_key]['fci_interpretation']})")

    return results


def plot_fci(fci_results: dict):
    """draw the forgotten crisis index comparison plot."""
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    labels = [v["label"] for v in fci_results.values()]
    fci_values = [v["fci"] for v in fci_results.values()]
    report_counts = [v["report_count"] for v in fci_results.values()]
    affected = [v["total_affected"] / 1_000_000 for v in fci_results.values()]
    colors = [IMPACT[k]["color"] for k in fci_results.keys()]

    fig, axes = plt.subplots(1, 3, figsize=(16, 6))
    fig.suptitle("Forgotten Crisis Index Analysis", fontsize=16, fontweight="bold")

    # panel 1: fci bar
    bars = axes[0].bar(labels, fci_values, color=colors, width=0.5)
    axes[0].set_title("Forgotten Crisis Index\n(Reports / 1K Affected)", fontweight="bold")
    axes[0].set_ylabel("FCI (higher = more coverage per person)")
    for bar, val in zip(bars, fci_values):
        axes[0].text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.0005,
                     f"{val:.4f}", ha="center", va="bottom", fontsize=10, fontweight="bold")
    axes[0].set_ylim(0, max(fci_values) * 1.4)

    # panel 2: report counts
    bars2 = axes[1].bar(labels, report_counts, color=colors, width=0.5)
    axes[1].set_title("Total Reports Scraped\n(Media Attention)", fontweight="bold")
    axes[1].set_ylabel("Number of reports")
    for bar, val in zip(bars2, report_counts):
        axes[1].text(bar.get_x() + bar.get_width()/2, bar.get_height() + 2,
                     str(val), ha="center", va="bottom", fontsize=10, fontweight="bold")

    # panel 3: people affected
    bars3 = axes[2].bar(labels, affected, color=colors, width=0.5)
    axes[2].set_title("Total People Affected\n(Humanitarian Scale)", fontweight="bold")
    axes[2].set_ylabel("Millions of people affected")
    for bar, val in zip(bars3, affected):
        axes[2].text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.02,
                     f"{val:.1f}M", ha="center", va="bottom", fontsize=10, fontweight="bold")

    for ax in axes:
        ax.tick_params(axis="x", labelsize=9)

    plt.tight_layout()
    path = os.path.join(OUTPUT_DIR, "forgotten_crisis_index.png")
    plt.savefig(path, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"  Saved FCI plot to {path}")


def plot_vulnerability_benchmark():
    """
    task 3.2 — vulnerability benchmark
    a radar/spider chart comparing inform scores for india vs nigeria.
    """
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    categories = ["Hazard &\nExposure", "Vulnerability", "Lack of\nCoping Capacity", "Overall\nRisk"]
    fields = ["hazard_exposure", "vulnerability", "lack_coping_capacity", "overall_risk"]

    # close the radar by repeating the first value
    n = len(categories)
    angles = np.linspace(0, 2 * np.pi, n, endpoint=False).tolist()
    angles += angles[:1]

    fig, ax = plt.subplots(figsize=(9, 8), subplot_kw=dict(polar=True))
    ax.set_facecolor("#F5F5F5")

    for event_key, inform in INFORM.items():
        values = [inform[f] for f in fields]
        values += values[:1]
        color = IMPACT[event_key]["color"]
        ax.plot(angles, values, color=color, linewidth=2.5, linestyle="solid", marker="o", markersize=7)
        ax.fill(angles, values, color=color, alpha=0.15)

    # labels
    ax.set_xticks(angles[:-1])
    ax.set_xticklabels(categories, size=11, fontweight="bold")
    ax.set_ylim(0, 10)
    ax.set_yticks([2, 4, 6, 8, 10])
    ax.set_yticklabels(["2", "4", "6", "8", "10"], size=8, color="gray")
    ax.set_title("INFORM Risk Index — Vulnerability Benchmark\n(India vs Nigeria, 2024 Edition)",
                 fontsize=14, fontweight="bold", pad=20)

    # legend
    legend_patches = [
        mpatches.Patch(color=IMPACT[k]["color"], label=INFORM[k]["label"])
        for k in INFORM.keys()
    ]
    ax.legend(handles=legend_patches, loc="upper right", bbox_to_anchor=(1.35, 1.15),
              fontsize=11, frameon=True)

    # score annotations
    for event_key, inform in INFORM.items():
        color = IMPACT[event_key]["color"]
        for angle, field, cat in zip(angles[:-1], fields, categories):
            val = inform[field]
            ax.annotate(f"{val}", xy=(angle, val),
                        fontsize=9, color=color, fontweight="bold",
                        ha="center", va="center",
                        xytext=(angle, val + 0.6))

    plt.tight_layout()
    path = os.path.join(OUTPUT_DIR, "vulnerability_benchmark.png")
    plt.savefig(path, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"  Saved vulnerability benchmark radar to {path}")


def plot_impact_comparison():
    """stacked comparison of deaths, affected, and displaced folks."""
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    metrics = ["total_deaths", "total_displaced", "economic_damage_usd_m"]
    metric_labels = ["Deaths", "Displaced (K)", "Damage ($M)"]
    scale = [1, 1/1000, 1]

    fig, axes = plt.subplots(1, 3, figsize=(15, 6))
    fig.suptitle("Impact Comparison: Kerala 2018 vs Nigeria 2024", fontsize=16, fontweight="bold")

    events = list(IMPACT.keys())
    event_labels = [IMPACT[k]["label"] for k in events]
    colors = [IMPACT[k]["color"] for k in events]

    for idx, (metric, label, sc) in enumerate(zip(metrics, metric_labels, scale)):
        values = [IMPACT[k][metric] * sc for k in events]
        bars = axes[idx].bar(event_labels, values, color=colors, width=0.5)
        axes[idx].set_title(label, fontweight="bold", fontsize=12)
        for bar, val in zip(bars, values):
            display = f"{val:,.0f}"
            axes[idx].text(bar.get_x() + bar.get_width()/2, bar.get_height() + max(values)*0.02,
                           display, ha="center", va="bottom", fontsize=10, fontweight="bold")
        axes[idx].set_ylim(0, max(values) * 1.25)
        axes[idx].tick_params(axis="x", labelsize=9)

    plt.tight_layout()
    path = os.path.join(OUTPUT_DIR, "impact_comparison.png")
    plt.savefig(path, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"  Saved impact comparison to {path}")


def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    combined_path = os.path.join(PROC_DIR, "all_events_enriched.csv")
    if not os.path.exists(combined_path):
        raise FileNotFoundError(f"Run temporal_analysis.py first. Missing: {combined_path}")
    df_all = pd.read_csv(combined_path)

    # 3.1 Forgotten Crisis Index
    print(f"\n{'='*60}")
    print("Task 3.1 — Forgotten Crisis Index")
    print(f"{'='*60}")
    fci_results = compute_forgotten_crisis_index(df_all)
    plot_fci(fci_results)

    fci_path = os.path.join(PROC_DIR, "fci_results.json")
    with open(fci_path, "w") as f:
        json.dump(fci_results, f, indent=2)
    print(f"  Saved FCI results to {fci_path}")

    # 3.2 Vulnerability Benchmark
    print(f"\n{'='*60}")
    print("Task 3.2 — Vulnerability Benchmark (INFORM Risk Index)")
    print(f"{'='*60}")
    for event_key, inform in INFORM.items():
        print(f"  {inform['label']}:")
        for k, v in inform.items():
            if k != "label":
                print(f"    {k}: {v}")
    plot_vulnerability_benchmark()

    print(f"\n{'='*60}")
    print("Bonus — Impact Comparison Plot")
    print(f"{'='*60}")
    plot_impact_comparison()

    # save the inform + impact data
    inform_path = os.path.join(PROC_DIR, "inform_scores.json")
    with open(inform_path, "w") as f:
        json.dump(INFORM, f, indent=2)

    impact_path = os.path.join(PROC_DIR, "impact_data.json")
    with open(impact_path, "w") as f:
        json.dump(IMPACT, f, indent=2)

    print(f"\n{'='*60}")
    print("Phase 3 comparative analysis complete!")
    print(f"Plots saved to: {OUTPUT_DIR}")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
