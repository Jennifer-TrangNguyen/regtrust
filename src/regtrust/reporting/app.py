"""RegTrust compliance dashboard (Streamlit). Draws what `reporting.data` returns, nothing more.

Run with `regtrust report app --run runs/<run>.json` or `regtrust report app --demo`.
Approved findings only (G-013, G-054). The same rows could feed Power BI: see `export` in the CLI.
"""

from __future__ import annotations

import argparse
import sys

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from regtrust.pipeline.store import Store
from regtrust.reporting.data import NO_CLAUSE, build
from regtrust.reporting.demo import demo_reviews, demo_run
from regtrust.review.log import ReviewLog, load_run

STATUS_COLOURS = {"covered": "#2a9d8f", "partly-covered": "#e9c46a", "missing": "#d1495b"}
STATUS_LABELS = {"covered": "Covered", "partly-covered": "Partly covered", "missing": "Missing"}


def _args() -> argparse.Namespace:
    p = argparse.ArgumentParser()
    p.add_argument("--run")
    p.add_argument("--demo", action="store_true")
    p.add_argument("--data", default="data")
    return p.parse_args(sys.argv[1:])


@st.cache_resource
def _load(run_path: str | None, demo: bool, data: str):
    store = Store(f"{data}/regtrust.duckdb")
    if demo:
        reviews = ReviewLog()
        run = demo_run(store)
        demo_reviews(run, reviews)
    else:
        reviews = ReviewLog(f"{data}/reviews.duckdb")
        run = load_run(run_path)
    return build(run, reviews, store)


def trust_strip(d) -> None:
    t = d.trust
    c = st.columns(4)
    c[0].metric("Human-reviewed", f"{t.decided_share:.0%}")
    c[0].caption(f"{t.pending} of {t.findings_total} findings still pending")
    if t.benchmark_case:
        c[1].metric("GapBench", "PASS" if t.benchmark_passed else "FAIL")
        if t.gap_recall is not None:
            c[1].caption(f"Gap recall {t.gap_recall:.2f} on {t.benchmark_case}")
    rate = t.overturn_rate
    c[2].metric("Reviewer overturn rate", "n/a" if rate is None else f"{rate:.0%}")
    c[2].caption("Decided findings a person edited or rejected")
    c[3].metric("Regulation text", t.regulation)
    loaded = f", loaded {t.ingested_at:%d %b %Y}" if t.ingested_at else ""
    c[3].caption(f"Version {t.regulation_version}{loaded}")


def gaps_by_tier(d):
    rows = d.gaps_by_tier()
    if not rows:
        return None
    fig = px.bar(
        rows,
        x="count",
        y="tier",
        color="status",
        orientation="h",
        color_discrete_map=STATUS_COLOURS,
        labels={"count": "Open gaps", "tier": ""},
        category_orders={"tier": ["Tier 1", "Tier 2"], "status": ["missing", "partly-covered"]},
    )
    fig.for_each_trace(lambda tr: tr.update(name=STATUS_LABELS[tr.name]))
    fig.update_layout(height=220, margin=dict(l=0, r=0, t=10, b=0), legend_title_text="")
    return fig


def agent_trust(d):
    names = {
        "status_accuracy": "Status accuracy",
        "gap_recall": "Gap recall",
        "gap_precision": "Gap precision",
    }
    rows = [dict(r, metric=names[r["metric"]]) for r in d.agent_trust()]
    if not rows:
        return None
    fig = px.bar(
        rows,
        x="metric",
        y="value",
        color="run",
        barmode="group",
        range_y=[0, 1],
        labels={"value": "", "metric": "", "run": ""},
        color_discrete_sequence=["#264653", "#bdbdbd"],
    )
    fig.update_layout(height=280, margin=dict(l=0, r=0, t=10, b=0))
    return fig


def heatmap(d):
    cells = d.heatmap()
    parts, areas = d.regulation_parts, d.policy_areas
    level = {"covered": 0, "partly-covered": 1, "missing": 2}
    z = [[None] * len(areas) for _ in parts]
    text = [[""] * len(areas) for _ in parts]
    for c in cells:
        i, j = parts.index(c["regulation_part"]), areas.index(c["policy_area"])
        z[i][j], text[i][j] = level[c["worst"]], str(c["count"])
    scale = [
        [0, STATUS_COLOURS["covered"]],
        [0.5, STATUS_COLOURS["partly-covered"]],
        [1, STATUS_COLOURS["missing"]],
    ]
    fig = go.Figure(
        go.Heatmap(
            z=z,
            x=areas,
            y=parts,
            text=text,
            texttemplate="%{text}",
            colorscale=scale,
            zmin=0,
            zmax=2,
            showscale=False,
            xgap=2,
            ygap=2,
            hovertemplate="%{y}<br>%{x}<br>%{text} obligation(s)<extra></extra>",
        )
    )
    fig.update_layout(
        height=60 + 38 * len(parts),
        margin=dict(l=0, r=0, t=10, b=0),
        yaxis=dict(autorange="reversed"),
    )
    return fig


def treemap(d):
    rows = [dict(r, status_label=STATUS_LABELS[r["status"]]) for r in d.by_part()]
    if not rows:
        return None
    fig = px.treemap(
        rows,
        path=[px.Constant("All obligations"), "regulation_part", "status_label"],
        values="count",
        color="status",
        color_discrete_map={**STATUS_COLOURS, "(?)": "#f4f4f4"},
    )
    fig.update_layout(height=420, margin=dict(l=0, r=0, t=10, b=0))
    return fig


def main() -> None:
    a = _args()
    st.set_page_config(page_title="RegTrust compliance dashboard", layout="wide")
    if not a.demo and not a.run:
        st.error("Start with --run runs/<run>.json, or --demo.")
        return
    d = _load(a.run, a.demo, a.data)
    if a.demo:
        st.warning(
            "DEMO DATA. The findings are GapBench's reference run and the review decisions are "
            "simulated. Nothing here is a person's approval."
        )
    view = st.sidebar.radio("View", ["Board", "Management and analyst"])
    st.sidebar.caption(f"Run {d.run.run_id}\n\nCase {d.run.case_id}\n\nApproved findings only.")

    st.title("AML/CFT policy review" if view == "Board" else "AML/CFT policy review: detail")
    st.subheader(d.headline())
    trust_strip(d)

    if view == "Board":
        left, right = st.columns(2)
        with left:
            st.markdown("**Where must we act first?** Open gaps by priority tier")
            fig = gaps_by_tier(d)
            if fig:
                st.plotly_chart(fig, use_container_width=True)
            else:
                st.info("No open gaps.")
        with right:
            st.markdown("**Can we rely on the agent?** Benchmark scores against a no-AI baseline")
            fig = agent_trust(d)
            if fig:
                st.plotly_chart(fig, use_container_width=True)
            else:
                st.info("No benchmark score for this run.")
        return

    st.markdown("**Where are we covered?** Regulation part by policy area (worst status, count)")
    st.plotly_chart(heatmap(d), use_container_width=True)
    st.caption(f"'{NO_CLAUSE}' holds obligations with no clause at all.")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Where is the obligation load?** Obligations by regulation part")
        fig = treemap(d)
        if fig:
            st.plotly_chart(fig, use_container_width=True)
    with c2:
        st.markdown("**Where must we act first?** Open gaps by tier")
        fig = gaps_by_tier(d)
        if fig:
            st.plotly_chart(fig, use_container_width=True)
        st.markdown("**Can we rely on the agent?**")
        fig = agent_trust(d)
        if fig:
            st.plotly_chart(fig, use_container_width=True)
    st.markdown("**Approved findings**")
    st.dataframe(
        [
            {
                "Requirement": r.requirement_id,
                "Status": STATUS_LABELS[r.status.value],
                "Risk": r.risk.value,
                "Tier": r.tier,
                "Reason": r.reason,
                "Reviewer": r.reviewer,
                "Edited": "yes" if r.edited else "",
            }
            for r in sorted(d.rows, key=lambda r: (r.tier, r.requirement_id))
        ],
        use_container_width=True,
        hide_index=True,
    )
    st.markdown("**Planned views** (need data that does not exist yet)")
    st.markdown(
        "- Change funnel (Sankey) and open-gap burn-down: need change-mode runs over time.\n"
        "- Remediation timeline: needs remediation due dates on approved findings.\n"
        "- Control design x operating effectiveness 2x2: needs control assessment (plan D)."
    )


main()
