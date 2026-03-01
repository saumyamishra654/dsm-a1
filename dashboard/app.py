"""
disaster pulse dashboard (task 4.1)
=====================================
streamlit + plotly interactive dashboard
  - dual-timeline: how report volume grew for kerala 2018 vs nigeria 2024
  - resilience radar: looking at event stats from multiple angles
  - source breakdown and sentiment filters so you can slice the data

how to run it:
  streamlit run dashboard/app.py
"""

import json
import os
import sys

import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
import streamlit as st


st.set_page_config(
    page_title="Disaster Pulse Dashboard",
    page_icon="",
    layout="wide",
    initial_sidebar_state="expanded",
)


BASE_DIR = os.path.dirname(os.path.dirname(__file__))
PROC_DIR = os.path.join(BASE_DIR, "data", "processed")
RAW_DIR = os.path.join(BASE_DIR, "data", "raw")


COLORS = {
    "kerala_2018": "#1565C0",
    "nigeria_2024": "#BF360C",
}
LABELS = {
    "kerala_2018": "Kerala Floods 2018",
    "nigeria_2024": "Nigeria Floods 2024",
}


st.markdown("""
<style>
    .main { background-color: #0F1117; }
    .block-container { padding-top: 1.5rem; }
    h1 { color: #E0E0E0; font-size: 2rem; }
    h2, h3 { color: #BDBDBD; }
    .metric-card {
        background: #1E1E2E;
        border-radius: 10px;
        padding: 16px 20px;
        margin: 6px 0;
        border-left: 4px solid;
    }
    .stMetric label { color: #9E9E9E !important; }
    .stMetric div { color: #E0E0E0 !important; }
</style>
""", unsafe_allow_html=True)


@st.cache_data
def load_data():
    df = pd.read_csv(os.path.join(PROC_DIR, "all_events_enriched.csv"))
    df["date_parsed"] = pd.to_datetime(df["date_iso"], format="mixed", utc=True)
    df["date_only"] = pd.to_datetime(df["date_parsed"].dt.date)
    return df


def hex_to_rgba(hex_color, alpha):
    hex_color = hex_color.lstrip('#')
    return f"rgba({int(hex_color[0:2], 16)}, {int(hex_color[2:4], 16)}, {int(hex_color[4:6], 16)}, {alpha})"


@st.cache_data
def load_json(filename):
    with open(os.path.join(PROC_DIR, filename)) as f:
        return json.load(f)


def build_dual_timeline(df, source_filter):
    """tracks how the report volume piles up over time for both events, starting from onset."""
    ONSET = {
        "kerala_2018": pd.Timestamp("2018-08-08", tz="UTC"),
        "nigeria_2024": pd.Timestamp("2024-08-01", tz="UTC"),
    }

    fig = go.Figure()

    for event_key, label in LABELS.items():
        df_ev = df[df["event"] == event_key].copy()
        if source_filter != "All":
            df_ev = df_ev[df_ev["source_category"] == source_filter]

        onset = ONSET[event_key]
        df_ev["days"] = (df_ev["date_parsed"] - onset).dt.days
        df_ev = df_ev[df_ev["days"].between(-30, 365)].sort_values("days")

        # cumulative count over time
        df_ev["cum_count"] = range(1, len(df_ev) + 1)

        fig.add_trace(go.Scatter(
            x=df_ev["days"],
            y=df_ev["cum_count"],
            mode="lines",
            name=label,
            line=dict(color=COLORS[event_key], width=2.5),
            fill="tozeroy",
            fillcolor=hex_to_rgba(COLORS[event_key], 0.15),
            hovertemplate="Day %{x}: %{y} cumulative reports<extra>" + label + "</extra>",
        ))

    fig.update_layout(
        title="Dual-Timeline: Cumulative Report Volume (Days Since Event Onset)",
        xaxis_title="Days since event onset",
        yaxis_title="Cumulative report count",
        template="plotly_dark",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        hovermode="x unified",
        height=420,
        margin=dict(l=50, r=30, t=60, b=50),
    )
    fig.add_vline(x=0, line_dash="dash", line_color="gray", annotation_text="Event onset", annotation_position="top right")
    return fig


def build_resilience_radar(fci_data, inform_data, impact_data):
    # scale everything to a 0-10 range
    def norm(val, lo, hi):
        return round((val - lo) / (hi - lo) * 10, 2)

    axes = ["Hazard &\nExposure", "Vulnerability", "Lack of\nCoping", "Media\nCoverage", "Fatality\nSeverity"]

    kerala_vals = [
        inform_data["kerala_2018"]["hazard_exposure"],
        inform_data["kerala_2018"]["vulnerability"],
        inform_data["kerala_2018"]["lack_coping_capacity"],
        norm(fci_data["kerala_2018"]["fci"], 0, 0.4),
        norm(impact_data["kerala_2018"]["total_deaths"], 0, 600),
    ]
    nigeria_vals = [
        inform_data["nigeria_2024"]["hazard_exposure"],
        inform_data["nigeria_2024"]["vulnerability"],
        inform_data["nigeria_2024"]["lack_coping_capacity"],
        norm(fci_data["nigeria_2024"]["fci"], 0, 0.4),
        norm(impact_data["nigeria_2024"]["total_deaths"], 0, 600),
    ]

    fig = go.Figure()
    for vals, label, color in [
        (kerala_vals, LABELS["kerala_2018"], COLORS["kerala_2018"]),
        (nigeria_vals, LABELS["nigeria_2024"], COLORS["nigeria_2024"]),
    ]:
        fig.add_trace(go.Scatterpolar(
            r=vals + vals[:1],
            theta=axes + axes[:1],
            fill="toself",
            fillcolor=hex_to_rgba(color, 0.3),
            line=dict(color=color, width=2.5),
            name=label,
        ))

    fig.update_layout(
        polar=dict(
            radialaxis=dict(visible=True, range=[0, 10], gridcolor="#333", tickfont=dict(size=9)),
            angularaxis=dict(tickfont=dict(size=11)),
            bgcolor="#1E1E2E",
        ),
        showlegend=True,
        legend=dict(orientation="h", yanchor="bottom", y=-0.15, xanchor="center", x=0.5),
        template="plotly_dark",
        title="Resilience Radar: Multi-Axis Comparison",
        height=500,
        margin=dict(l=70, r=70, t=60, b=70),
    )
    return fig


def build_sentiment_timeline(df):
    """tracks the weekly average sentiment polarity as time goes on."""
    fig = go.Figure()
    for event_key, label in LABELS.items():
        df_ev = df[df["event"] == event_key].copy()
        df_ev = df_ev[df_ev["days_since_onset"].between(-7, 180)]
        df_ev["week"] = df_ev["days_since_onset"] // 7

        if df_ev.empty:
            continue

        weekly = df_ev.groupby("week")["sentiment_polarity"].mean().reset_index()

        fig.add_trace(go.Scatter(
            x=weekly["week"],
            y=weekly["sentiment_polarity"],
            mode="lines+markers",
            name=label,
            line=dict(color=COLORS[event_key], width=2),
            marker=dict(size=6),
            hovertemplate="Week %{x}: polarity %{y:.3f}<extra>" + label + "</extra>",
        ))

    fig.add_hline(y=0, line_dash="dot", line_color="gray")
    fig.update_layout(
        title="Sentiment Stability: Average Polarity by Week Post-Onset",
        xaxis_title="Weeks since onset",
        yaxis_title="Avg. sentiment polarity",
        template="plotly_dark",
        hovermode="x unified",
        height=380,
        margin=dict(l=50, r=30, t=50, b=50),
        yaxis=dict(range=[-0.4, 0.4]),
    )
    return fig


def build_source_pie(df, event_key):
    cats = df[df["event"] == event_key]["source_category"].value_counts()
    color_seq = ["#1565C0", "#2E7D32", "#BF360C", "#C62828", "#6A1B9A", "#00838F", "#F57F17", "#757575"]
    fig = go.Figure(go.Pie(
        labels=cats.index,
        values=cats.values,
        hole=0.4,
        marker=dict(colors=color_seq[:len(cats)]),
        textinfo="label+percent",
        hovertemplate="%{label}: %{value} reports<extra></extra>",
    ))
    fig.update_layout(
        template="plotly_dark",
        showlegend=False,
        height=320,
        margin=dict(l=20, r=20, t=20, b=20),
    )
    return fig




st.title("Disaster Pulse Dashboard")
st.caption("Comparing Kerala Floods 2018 (Historical) vs Nigeria Floods 2024 (Recent) | Data: ReliefWeb")

# --- load data ---
try:
    df = load_data()
    fci_data = load_json("fci_results.json")
    inform_data = load_json("inform_scores.json")
    impact_data = load_json("impact_data.json")
    response_data = load_json("response_deltas.json")
except Exception as e:
    st.error(f"Error loading data: {e}. Run the analysis scripts first.")
    st.stop()

# --- sidebar ---
with st.sidebar:
    st.header("Filters")
    source_types = ["All"] + sorted(df["source_category"].dropna().unique().tolist())
    source_filter = st.selectbox("Filter by Source Type", source_types)
    st.divider()
    st.subheader("Event Metadata")
    for ek, label in LABELS.items():
        rd = response_data.get(ek, {})
        st.markdown(f"**{label}**")
        st.caption(f"Onset: `{rd.get('event_onset','?')}`")
        st.caption(f"First report: `{rd.get('first_report_date','?')}`")
        st.caption(f"Response delta: `{rd.get('response_delta_days','?')} days`")
        st.divider()

# --- kpi row ---
col1, col2, col3, col4, col5, col6 = st.columns(6)
col1.metric("Kerala Reports", f"{fci_data['kerala_2018']['report_count']}")
col2.metric("Kerala Affected", f"{impact_data['kerala_2018']['total_affected']/1e6:.1f}M")
col3.metric("Kerala FCI", f"{fci_data['kerala_2018']['fci']:.3f}")
col4.metric("Nigeria Reports", f"{fci_data['nigeria_2024']['report_count']}")
col5.metric("Nigeria Affected", f"{impact_data['nigeria_2024']['total_affected']/1e6:.1f}M")
col6.metric("Nigeria FCI", f"{fci_data['nigeria_2024']['fci']:.3f}")

st.divider()

# --- dual-timeline plot ---
st.plotly_chart(build_dual_timeline(df, source_filter), use_container_width=True)

st.divider()

# --- radar + sentiment plots ---
col_radar, col_sent = st.columns([1, 1])
with col_radar:
    st.plotly_chart(build_resilience_radar(fci_data, inform_data, impact_data), use_container_width=True)
with col_sent:
    st.plotly_chart(build_sentiment_timeline(df), use_container_width=True)

st.divider()

# --- source pies ---
st.subheader("Source Category Breakdown")
col_k, col_n = st.columns(2)
with col_k:
    st.caption(LABELS["kerala_2018"])
    st.plotly_chart(build_source_pie(df, "kerala_2018"), use_container_width=True)
with col_n:
    st.caption(LABELS["nigeria_2024"])
    st.plotly_chart(build_source_pie(df, "nigeria_2024"), use_container_width=True)

st.divider()

# --- fci explanation section ---
st.subheader("Forgotten Crisis Index")
col_fci1, col_fci2 = st.columns(2)
fci_fig = go.Figure(go.Bar(
    x=[LABELS[k] for k in fci_data],
    y=[fci_data[k]["fci"] for k in fci_data],
    marker_color=[COLORS[k] for k in fci_data],
    text=[f"{fci_data[k]['fci']:.4f}" for k in fci_data],
    textposition="outside",
))
fci_fig.update_layout(
    template="plotly_dark",
    yaxis_title="FCI (Reports / 1K Affected)",
    height=320,
    margin=dict(l=50, r=30, t=30, b=50),
)
col_fci1.plotly_chart(fci_fig, use_container_width=True)
col_fci2.markdown("""
**Forgotten Crisis Index = Reports / (Affected Population / 1000)**

| Event | FCI | Verdict |
|---|---|---|
| Kerala 2018 | 0.064 | Under-reported |
| Nigeria 2024 | 0.305 | Over-covered |

Kerala 2018 affected **5.4M people** but generated fewer reports per person than Nigeria 2024 (1.3M affected). Despite its larger humanitarian scale, Kerala received proportionally less international media and NGO coverage — making it the "forgotten" crisis relative to Nigeria.

This may reflect the maturity of India's domestic response system, which reduced the need for international appeals.
""")

st.caption("Data source: ReliefWeb | INFORM Risk Index (JRC, 2024) | Built for DSM Assignment 1")
