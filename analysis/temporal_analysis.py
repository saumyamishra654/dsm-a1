"""
temporal & entity analysis (task 2)
=====================================
what it does:
  2.1 response delta — time between event onset and first news report
  2.2 sentiment analysis — textblob polarity on report titles
  2.3 entity extraction — keyword-based source org classification
  2.4 sentiment stability — rolling average sentiment over time

how to run it:
  python analysis/temporal_analysis.py
"""

import csv
import json
import os
import re
from collections import Counter
from datetime import datetime, timedelta

import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from textblob import TextBlob


DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")
RAW_DIR = os.path.join(DATA_DIR, "raw")
PROC_DIR = os.path.join(DATA_DIR, "processed")
OUTPUT_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "outputs")

EVENTS = {
    "kerala_2018": {
        "csv": "kerala_2018_updates.csv",
        "label": "Kerala Floods 2018",
        "onset_date": "2018-08-08",  # major flooding began aug 8
        "color": "#2196F3",
    },
    "nigeria_2024": {
        "csv": "nigeria_2024_updates.csv",
        "label": "Nigeria Floods 2024",
        "onset_date": "2024-08-01",  # flooding began late july/early aug
        "color": "#E65100",
    },
}

# keyword-based rules for source org classification
SOURCE_RULES = {
    "UN Agency": [
        "ocha", "unicef", "unhcr", "wfp", "who", "undp", "fao", "iom",
        "undrr", "unep", "un women", "unfpa", "unops", "un habitat",
        "united nations", "unosat",
    ],
    "Red Cross / Red Crescent": [
        "ifrc", "icrc", "red cross", "red crescent",
    ],
    "NGO": [
        "oxfam", "save the children", "care", "msf", "médecins sans frontières",
        "caritas", "world vision", "actionaid", "mercy corps", "plan international",
        "christian aid", "concern", "tearfund", "acted", "nrc", "irc",
        "norwegian refugee council", "international rescue committee",
        "relief international", "handicap international", "humanity & inclusion",
        "médecins du monde", "acf", "action contre la faim", "premier urgence",
    ],
    "Government": [
        "govt", "government", "ministry", "national emergency", "nema",
        "state disaster", "ndma", "fema", "civil protection",
        "meteorological department", "india meteorological",
    ],
    "International Media": [
        "reuters", "bbc", "al jazeera", "afp", "associated press",
        "france 24", "cnn", "guardian", "new york times", "washington post",
    ],
    "Regional / Intergovernmental": [
        "ecowas", "african union", "european commission", "echo", "dg echo",
        "escap", "asean", "world bank", "imf", "adb",
    ],
    "Research / Academic": [
        "cmid", "university", "institute", "research", "academic",
        "lancet", "nature", "science",
    ],
}


def classify_source(source_name: str) -> str:
    """figure out which category a source org belongs to using keywords."""
    lower = source_name.lower()
    for category, keywords in SOURCE_RULES.items():
        if any(kw in lower for kw in keywords):
            return category
    return "Other"


def analyze_sentiment(title: str) -> dict:
    """run textblob sentiment on a title and get back polarity and subjectivity."""
    blob = TextBlob(title)
    polarity = blob.sentiment.polarity      # -1 to 1
    subjectivity = blob.sentiment.subjectivity  # 0 to 1

    if polarity > 0.05:
        label = "POSITIVE"
    elif polarity < -0.05:
        label = "NEGATIVE"
    else:
        label = "NEUTRAL"

    return {
        "polarity": round(polarity, 4),
        "subjectivity": round(subjectivity, 4),
        "label": label,
    }


def load_and_enrich(event_key: str, event_config: dict) -> pd.DataFrame:
    """load the updates csv and sentiment and source classification."""
    csv_path = os.path.join(RAW_DIR, event_config["csv"])
    df = pd.read_csv(csv_path)

    # Parse dates
    df["date_parsed"] = pd.to_datetime(df["date_iso"], format="mixed", utc=True)
    df["date_only"] = df["date_parsed"].dt.date

    # Sentiment analysis on titles
    print(f"  Running sentiment analysis on {len(df)} titles...")
    sentiments = df["title"].apply(analyze_sentiment)
    df["sentiment_polarity"] = sentiments.apply(lambda s: s["polarity"])
    df["sentiment_subjectivity"] = sentiments.apply(lambda s: s["subjectivity"])
    df["sentiment_label"] = sentiments.apply(lambda s: s["label"])

    # Source classification
    print(f"  Classifying {df['source'].nunique()} unique sources...")
    df["source_category"] = df["source"].apply(classify_source)

    # Event metadata
    df["event"] = event_key
    df["event_label"] = event_config["label"]
    onset = pd.Timestamp(event_config["onset_date"], tz="UTC")
    df["days_since_onset"] = (df["date_parsed"] - onset).dt.days

    return df


def compute_response_delta(df: pd.DataFrame, event_config: dict) -> dict:
    """task 2.1: check the time gap between event onset and the first report."""
    onset = pd.Timestamp(event_config["onset_date"], tz="UTC")
    earliest_report = df["date_parsed"].min()

    delta = earliest_report - onset
    return {
        "event_onset": str(onset.date()),
        "first_report_date": str(earliest_report.date()),
        "first_report_title": df.loc[df["date_parsed"].idxmin(), "title"],
        "response_delta_hours": round(delta.total_seconds() / 3600, 1),
        "response_delta_days": delta.days,
    }


def plot_sentiment_stability(df_all: pd.DataFrame, events_config: dict):
    """task 2.4: plot the rolling average sentiment over time for both events."""
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    fig, axes = plt.subplots(2, 1, figsize=(14, 10), sharex=False)
    fig.suptitle("Sentiment Stability Over Time", fontsize=16, fontweight="bold", y=0.95)

    for idx, (event_key, config) in enumerate(events_config.items()):
        ax = axes[idx]
        df_event = df_all[df_all["event"] == event_key].copy()
        df_event = df_event.sort_values("date_parsed")

        # just look at first 180 days after onset to keep it clean
        df_event = df_event[df_event["days_since_onset"].between(-7, 180)]

        if df_event.empty:
            continue

        # group it by week (relative to onset)
        df_event["week"] = df_event["days_since_onset"] // 7

        weekly = df_event.groupby("week").agg(
            mean_polarity=("sentiment_polarity", "mean"),
            count=("sentiment_polarity", "count"),
            positive_pct=("sentiment_label", lambda x: (x == "POSITIVE").mean()),
            negative_pct=("sentiment_label", lambda x: (x == "NEGATIVE").mean()),
        ).reset_index()

        # Plot
        ax.bar(weekly["week"], weekly["count"], alpha=0.15, color=config["color"], label="Report count")
        ax2 = ax.twinx()
        ax2.plot(weekly["week"], weekly["mean_polarity"], color=config["color"],
                 linewidth=2, marker="o", markersize=4, label="Avg. sentiment")
        ax2.axhline(y=0, color="gray", linestyle="--", alpha=0.5)
        ax2.set_ylabel("Avg. Sentiment Polarity", fontsize=11)
        ax2.set_ylim(-0.5, 0.5)

        ax.set_xlabel("Weeks since event onset", fontsize=11)
        ax.set_ylabel("Number of reports", fontsize=11)
        ax.set_title(config["label"], fontsize=13, fontweight="bold")

        # combined legend
        lines1, labels1 = ax.get_legend_handles_labels()
        lines2, labels2 = ax2.get_legend_handles_labels()
        ax.legend(lines1 + lines2, labels1 + labels2, loc="upper right", fontsize=9)

    plt.tight_layout(rect=[0, 0, 1, 0.93])
    path = os.path.join(OUTPUT_DIR, "sentiment_stability.png")
    plt.savefig(path, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"  Saved sentiment stability plot to {path}")


def plot_source_distribution(df_all: pd.DataFrame, events_config: dict):
    """plot the source category distribution side by side."""
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    fig, axes = plt.subplots(1, 2, figsize=(14, 6))
    fig.suptitle("Source Category Distribution", fontsize=16, fontweight="bold")

    for idx, (event_key, config) in enumerate(events_config.items()):
        ax = axes[idx]
        df_event = df_all[df_all["event"] == event_key]
        counts = df_event["source_category"].value_counts()

        colors_map = {
            "UN Agency": "#1565C0",
            "NGO": "#2E7D32",
            "Government": "#BF360C",
            "Red Cross / Red Crescent": "#C62828",
            "International Media": "#6A1B9A",
            "Regional / Intergovernmental": "#00838F",
            "Research / Academic": "#F57F17",
            "Other": "#757575",
        }
        bar_colors = [colors_map.get(cat, "#757575") for cat in counts.index]

        bars = ax.barh(counts.index, counts.values, color=bar_colors)
        ax.set_title(config["label"], fontsize=13, fontweight="bold")
        ax.set_xlabel("Number of reports")

        # Add count labels
        for bar, count in zip(bars, counts.values):
            ax.text(bar.get_width() + 1, bar.get_y() + bar.get_height()/2,
                    str(count), va="center", fontsize=9)

    plt.tight_layout()
    path = os.path.join(OUTPUT_DIR, "source_distribution.png")
    plt.savefig(path, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"  Saved source distribution plot to {path}")


def plot_sentiment_distribution(df_all: pd.DataFrame, events_config: dict):
    """plot out sentiment label distribution for both events."""
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    fig.suptitle("Sentiment Distribution of Report Titles", fontsize=16, fontweight="bold")

    sentiment_colors = {"POSITIVE": "#4CAF50", "NEUTRAL": "#9E9E9E", "NEGATIVE": "#F44336"}

    for idx, (event_key, config) in enumerate(events_config.items()):
        ax = axes[idx]
        df_event = df_all[df_all["event"] == event_key]
        counts = df_event["sentiment_label"].value_counts()

        colors = [sentiment_colors.get(label, "#757575") for label in counts.index]
        wedges, texts, autotexts = ax.pie(
            counts.values, labels=counts.index, colors=colors,
            autopct="%1.1f%%", startangle=90, textprops={"fontsize": 10}
        )
        ax.set_title(config["label"], fontsize=13, fontweight="bold")

    plt.tight_layout()
    path = os.path.join(OUTPUT_DIR, "sentiment_distribution.png")
    plt.savefig(path, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"  Saved sentiment distribution plot to {path}")


def main():
    os.makedirs(PROC_DIR, exist_ok=True)
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    all_dfs = []
    deltas = {}

    for event_key, config in EVENTS.items():
        print(f"\n{'='*60}")
        print(f"Analyzing: {config['label']}")
        print(f"{'='*60}")

        # load and enrich data
        df = load_and_enrich(event_key, config)
        all_dfs.append(df)

        # 2.1 Response Delta
        print("\n  [2.1] Response Delta:")
        delta = compute_response_delta(df, config)
        deltas[event_key] = delta
        print(f"    Event onset: {delta['event_onset']}")
        print(f"    First report: {delta['first_report_date']}")
        print(f"    Delta: {delta['response_delta_hours']} hours ({delta['response_delta_days']} days)")
        print(f"    First report title: {delta['first_report_title'][:80]}")

        # 2.2 sentiment summary
        print(f"\n  [2.2] Sentiment Summary:")
        print(f"    Mean polarity: {df['sentiment_polarity'].mean():.4f}")
        print(f"    Labels: {df['sentiment_label'].value_counts().to_dict()}")

        # 2.3 entity classification summary
        print(f"\n  [2.3] Source Categories:")
        for cat, count in df["source_category"].value_counts().items():
            print(f"    {cat}: {count}")

        # save the enriched data
        enriched_path = os.path.join(PROC_DIR, f"{event_key}_enriched.csv")
        df.to_csv(enriched_path, index=False)
        print(f"\n  Saved enriched data to {enriched_path}")

    # combine data for cross-event plots
    df_all = pd.concat(all_dfs, ignore_index=True)

    # 2.4 Plots
    print(f"\n{'='*60}")
    print("Generating plots...")
    print(f"{'='*60}")

    plot_sentiment_stability(df_all, EVENTS)
    plot_source_distribution(df_all, EVENTS)
    plot_sentiment_distribution(df_all, EVENTS)

    # save response deltas
    deltas_path = os.path.join(PROC_DIR, "response_deltas.json")
    with open(deltas_path, "w") as f:
        json.dump(deltas, f, indent=2)
    print(f"  Saved response deltas to {deltas_path}")

    # save combined enriched data
    combined_path = os.path.join(PROC_DIR, "all_events_enriched.csv")
    df_all.to_csv(combined_path, index=False)
    print(f"  Saved combined data to {combined_path}")

    print(f"\n{'='*60}")
    print("Phase 2 analysis complete!")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
