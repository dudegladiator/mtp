"""Interactive explanation and saved evidence for the RFQ research models."""

import hashlib
import json
import posixpath
import re
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st
from matplotlib.figure import Figure

from mtp.demo import run_demo
from mtp.quotes import LogisticQuoteModel
from mtp.reporting import csv_text, json_text, source_hash
from mtp.research_results import (
    STUDIES,
    artifact_path,
    estimation_rows,
    load_study,
    matched_rows,
)

ROOT = Path(__file__).resolve().parent
DEMO_CONFIG = ROOT / "configs/demo.json"
GITHUB = "https://github.com/dudegladiator/mtp"
POLICIES = {
    "risk_only": "Risk only",
    "raw_target": "Raw service target",
    "quality_target": "Quality service target",
}

st.set_page_config(page_title="RFQ market making", page_icon="📊", layout="wide")


@st.cache_data(max_entries=8, show_spinner=False)
def demo_bundle(
    config_path, config_sha256, model_sha256, seed, risk, target, strength, sensitivity
):
    """Include configuration content and model source in every calculation key."""
    return run_demo(
        config_path,
        seed=seed,
        risk_aversion=risk,
        target=target,
        strength=strength,
        sensitivity=sensitivity,
    )


def download(label, data, filename, mime="text/csv", key=None):
    st.download_button(label, data, file_name=filename, mime=mime, key=key)


def overview():
    st.caption("RESEARCH QUESTION")
    st.header("Can better service allocation improve dealer economics?")
    st.markdown(
        "Compare raw and quality-adjusted quoting at the **same attained quality service**, "
        "while holding cost information constant. Quality weights shift service toward "
        "less costly flow. The saved studies test when that improves net PnL minus "
        "inventory risk, and when the advantage disappears."
    )
    first, second, third = st.columns(3)
    first.metric("Research foundations", "4 papers")
    second.metric("Saved studies", str(len(STUDIES)))
    third.metric("Matched comparisons", "12 pairs")
    st.subheader("From inventory control to service quality")
    st.dataframe(
        pd.DataFrame(
            [
                ("G2017", "Inventory-aware market making", "Conditional Figures 8 and 9 match"),
                ("BEGV", "Quadratic and multi-asset approximation", "Selected Figures 8 to 11"),
                ("BC2026", "Raw hit-ratio targeting", "Conditional Figures 1 to 5 reconstruction"),
                (
                    "N2026",
                    "Quality-adjusted service",
                    "Synthetic mechanism; 20-bond tables pending",
                ),
            ],
            columns=["Source", "Contribution", "Reproduction status"],
        ),
        hide_index=True,
        width="stretch",
    )
    left, right = st.columns(2)
    with left:
        st.subheader("What the evidence supports")
        st.markdown(
            "The baseline saved comparison improves expected economic value at matched "
            "quality service. Equal costs remove the advantage. Overestimated costs "
            "largely remove it, and several paired confidence intervals include zero. "
            "Inspect these neutral and adverse cases in **Research evidence**."
        )
    with right:
        st.subheader("Explore the mechanism")
        st.markdown(
            "**Quote lab:** change a logistic quote and inspect its fill/revenue tradeoff.\n\n"
            "**RFQ replay:** run one small scenario and step through the same RFQs under "
            "three policies.\n\n**Research evidence:** inspect preserved results, uncertainty, "
            "source assumptions and original artifacts."
        )
    st.info(
        "Matched research results use the actual synthetic market for offline calibration. "
        "They compare declared target families, not globally optimal constrained frontiers. "
        "The interactive replay uses the same preferred target for both policies and does "
        "not match attained service."
    )
    st.subheader("Read the research")
    for column, (label, filename) in zip(
        st.columns(3),
        [
            ("Research report", "research-report.md"),
            ("MTP 2 proposal", "mtp2-proposal.md"),
            ("Source audit", "source-audit.md"),
        ],
    ):
        with column:
            download(label, (ROOT / "docs" / filename).read_bytes(), filename, "text/markdown")
    st.markdown(f"[Versioned papers and checksums]({GITHUB}/tree/main/papers)")


def quote_lab():
    st.header("A quote trades spread against execution")
    st.markdown(
        "The dealer quotes an offset from the reference price. A wider offset earns more "
        "per fill but reduces the logistic fill probability: "
        r"$f(\delta)=1/(1+\exp(\alpha+\beta\delta))$."
    )
    controls, charts = st.columns([1, 3])
    with controls:
        alpha = st.slider("Fill intercept α", -2.0, 4.0, 2.0, 0.1, key="quote_alpha")
        beta = st.slider("Fill sensitivity β", 0.2, 4.0, 2.0, 0.1, key="quote_beta")
        model = LogisticQuoteModel(alpha, beta)
        optimum = model.optimal_offset()
        maximum_offset = max(3.0, float(np.ceil(optimum * 1.2)))
        offset = st.slider("Quote offset", 0.0, maximum_offset, 0.5, 0.05, key="quote_offset")
        st.caption("Offsets: currency per asset unit. Probability: per RFQ opportunity.")
    with charts:
        columns = st.columns(3)
        columns[0].metric("Fill probability", f"{float(model.fill_probability(offset)):.2%}")
        columns[1].metric("Expected spread revenue", f"{float(model.expected_revenue(offset)):.5f}")
        columns[2].metric("Revenue-maximizing offset", f"{optimum:.4f}")
        offsets = np.linspace(0, maximum_offset, 181)
        frame = pd.DataFrame(
            {
                "offset": offsets,
                "Fill probability": model.fill_probability(offsets),
                "Expected spread revenue": model.expected_revenue(offsets),
            }
        ).set_index("offset")
        left, right = st.columns(2)
        with left:
            st.line_chart(frame["Fill probability"], x_label="Quote offset", width="stretch")
        with right:
            st.line_chart(frame["Expected spread revenue"], x_label="Quote offset", width="stretch")
        st.caption(
            "Expected spread revenue is offset × fill probability per requested asset unit. "
            "This static example has zero inventory and flow costs. The replay adds both."
        )
        download(
            "Download quote curve",
            csv_text(frame.reset_index().to_dict("records")),
            "quote-curve.csv",
        )


def move_replay(amount, *, pause=True):
    last = len(st.session_state.demo_bundle["tape"]) - 1
    st.session_state.replay_cursor = min(last, max(0, st.session_state.replay_cursor + amount))
    if pause:
        st.session_state.replay_playing = False


def reset_replay():
    st.session_state.replay_cursor = 0
    st.session_state.replay_playing = False


def toggle_replay():
    st.session_state.replay_playing = not st.session_state.replay_playing


def replay_snapshot(bundle, policy):
    last = len(bundle["tape"]) - 1
    if st.session_state.replay_playing:
        move_replay(1, pause=False)
        if st.session_state.replay_cursor == last:
            st.session_state.replay_playing = False
            st.rerun()
    cursor = st.session_state.replay_cursor
    prefix = bundle["ledgers"][policy][: cursor + 1]
    current = prefix[-1]
    st.progress(cursor / last, text=f"Event {cursor} of {last} · {current['kind']}")
    st.caption(
        f"Time {current['time']:.4f} day · Reference {current['reference_price']:.4f} · "
        f"Side: {current['side'] or 'none'} · Size: {current['size'] or 'none'} · "
        f"Flow: {current['flow'] or 'none'} · Outcome: {current['outcome']}"
    )
    quote, probability, inventory, cash, pnl = st.columns(5)
    quote.metric(
        "Current quote",
        "Unavailable" if current["quote_price"] is None else f"{current['quote_price']:.4f}",
    )
    probability.metric(
        "Fill probability",
        "N/A" if current["fill_probability"] is None else f"{current['fill_probability']:.2%}",
    )
    inventory.metric("Current inventory", f"{current['inventory']:g}")
    cash.metric("Current cash", f"{current['cash']:,.2f}")
    pnl.metric("Current net marked PnL", f"{current['pnl']:.4f}")
    left, right = st.columns(2)
    for column, field, title in (
        (left, "inventory", "Inventory through current event"),
        (right, "pnl", "Net marked PnL through current event"),
    ):
        with column:
            st.markdown(f"**{title}**")
            st.line_chart(
                pd.DataFrame(
                    {
                        POLICIES[name]: [row[field] for row in rows[: cursor + 1]]
                        for name, rows in bundle["ledgers"].items()
                    }
                ).rename_axis("Event"),
                width="stretch",
            )
    st.subheader("Ledger through current event")
    st.dataframe(pd.DataFrame(prefix), hide_index=True, width="stretch")
    download("Download visible ledger", csv_text(prefix), f"{policy}-prefix.csv")


def replay():
    st.header("One tape, three quoting policies")
    st.markdown(
        "Apply a small synthetic scenario, then inspect each RFQ and its accounting. "
        "Every policy sees the same requests, price path and fill draws."
    )
    st.warning(
        "Same preferred targets are not matched service. This replay illustrates behavior; "
        "use the saved matched-service study for economic comparisons at equal attained service."
    )
    with st.container(border=True):
        columns = st.columns(5)
        seed = columns[0].number_input(
            "Seed", min_value=0, max_value=1000000, value=2026, step=1, key="demo_seed"
        )
        risk = columns[1].number_input(
            "Risk aversion", min_value=0.0, max_value=0.2, value=0.03, step=0.01, key="demo_risk"
        )
        target = columns[2].slider("Preferred target", 0.01, 0.5, 0.2, 0.01, key="demo_target")
        strength = columns[3].slider("Target strength", 0.0, 20.0, 8.0, 1.0, key="demo_strength")
        sensitivity = columns[4].slider(
            "Quality sensitivity", 0.0, 5.0, 3.0, 0.25, key="demo_sensitivity"
        )
        submitted = st.button("Run illustrative scenario", key="demo_run", type="primary")
    if submitted:
        with st.spinner("Solving the small inventory controls and recording the RFQ tape..."):
            st.session_state.demo_bundle = demo_bundle(
                str(DEMO_CONFIG),
                hashlib.sha256(DEMO_CONFIG.read_bytes()).hexdigest(),
                source_hash(),
                int(seed),
                risk,
                target,
                strength,
                sensitivity,
            )
        reset_replay()
    bundle = st.session_state.demo_bundle
    if bundle is None:
        st.info("Choose parameters and press Run to create the illustrative replay.")
        st.caption(
            "Bounded scenario: 11 inventory states, 180 time steps, two sizes and two flows."
        )
        return
    applied = bundle["parameters"]
    st.caption(
        f"Applied run: seed {applied['seed']} · risk {applied['risk_aversion']:g} · "
        f"preferred target {applied['target']:.0%} · strength {applied['strength']:g} · "
        f"sensitivity {applied['sensitivity']:g}. Pending inputs apply only after Run."
    )
    policy = st.selectbox(
        "Replay policy", list(POLICIES), format_func=POLICIES.get, key="replay_policy"
    )
    with st.expander("Initial quote offsets by inventory", expanded=False):
        quotes = pd.DataFrame(bundle["quotes"][policy])
        left, right = st.columns(2)
        flow = left.selectbox("Flow", quotes["flow"].unique(), key="initial_quote_flow")
        size = right.selectbox("Request size", quotes["size"].unique(), key="initial_quote_size")
        selected = quotes[(quotes["flow"] == flow) & (quotes["size"] == size)]
        st.line_chart(
            selected.set_index("inventory")[["bid_offset", "ask_offset"]],
            width="stretch",
            y_label="Offset (currency per asset unit)",
        )
        st.caption("Quotes at time zero. Missing quotes are blocked by the hard inventory limit.")
        download(
            "Download initial quotes",
            csv_text(bundle["quotes"][policy]),
            f"{policy}-initial-quotes.csv",
        )
    last = len(bundle["tape"]) - 1
    controls = st.columns(4)
    controls[0].button("Reset", key="replay_reset", on_click=reset_replay, width="stretch")
    controls[1].button(
        "Previous",
        key="replay_previous",
        on_click=move_replay,
        args=(-1,),
        disabled=st.session_state.replay_cursor == 0 and not st.session_state.replay_playing,
        width="stretch",
    )
    controls[2].button(
        "Next",
        key="replay_next",
        on_click=move_replay,
        args=(1,),
        disabled=st.session_state.replay_cursor == last,
        width="stretch",
    )
    controls[3].button(
        "Pause" if st.session_state.replay_playing else "Play",
        key="replay_play",
        on_click=toggle_replay,
        disabled=st.session_state.replay_cursor == last,
        width="stretch",
    )
    st.caption("Playback advances the stored ledger only. It does not rerun the simulation.")
    snapshot = st.fragment(run_every=0.7 if st.session_state.replay_playing else None)(
        replay_snapshot
    )
    snapshot(bundle, policy)
    st.divider()
    st.subheader("Full illustrative run")
    st.caption("Final outcomes below describe the entire run, including events beyond the cursor.")
    summaries = []
    for name, summary in bundle["summaries"].items():
        summaries.append(
            {
                "policy": POLICIES[name],
                "net_pnl": summary["pnl"],
                "inventory_risk_cost": summary["inventory_risk_cost"],
                "economic_value": summary["economic_objective"],
                "realized_raw_volume_ratio": summary["size_weighted_hit_ratio"],
                "realized_quality_volume_ratio": summary["quality_adjusted_hit_ratio"],
                "path_raw_probability_service": summary["raw_time_average_instantaneous_service"],
                "path_quality_probability_service": summary["time_average_instantaneous_service"],
                "actual_flow_cost": summary["flow_cost"],
                "inventory_exposure": summary["inventory_exposure"],
            }
        )
    st.dataframe(pd.DataFrame(summaries), hide_index=True, width="stretch")
    st.info(
        "Probability-service integrals are evaluated along each realized inventory path, "
        "not as unconditional forward expectations. Realized raw and quality volume ratios "
        "use actual fills and requested volume; they are different quantities. Economic value "
        "is net PnL minus inventory risk, with zero evaluation service penalty."
    )
    st.caption(
        "Units: time in days, inventory in asset units, cash/PnL in currency; "
        "inventory exposure in squared asset units × day. Service is a fraction."
    )
    download("Download full run summary", csv_text(summaries), "demo-summary.csv")
    download(
        "Download applied run and ledgers", json_text(bundle), "demo-run.json", "application/json"
    )


def research_notes(notes, slug):
    """Keep saved prose while making its repository-relative links navigable."""
    notes = re.sub(r"^\s*!\[[^\]]*\]\([^\n]+\)\s*$", "", notes, flags=re.MULTILINE)

    def link(match):
        label, target = match.groups()
        if target.startswith(("https://", "http://", "#")):
            return match.group(0)
        filename, _, fragment = target.partition("#")
        relative = posixpath.normpath(f"results/{slug}/{filename}")
        path = ROOT / relative
        if not path.exists() or not path.resolve().is_relative_to(ROOT):
            return label
        kind = "tree" if path.is_dir() else "blob"
        suffix = f"#{fragment}" if fragment else ""
        return f"[{label}]({GITHUB}/{kind}/main/{relative}{suffix})"

    return re.sub(r"(?<!!)\[([^\]]+)\]\(([^)]+)\)", link, notes)


def matched_evidence(summary):
    rows = matched_rows(summary)
    matches = [match for case in summary["cases"] for match in case["matches"]]
    for row, match in zip(rows, matches):
        if row["status"] == "matched":
            for policy in ("raw", "quality"):
                row[policy + "_inventory_risk_cost"] = match["policies"][policy]["forward"][
                    "inventory_risk_cost"
                ]
                row[policy + "_preferred_target"] = match["calibration"][policy]["target_level"]
    frame = pd.DataFrame(rows)
    left, right = st.columns(2)
    case = left.selectbox("Case", list(dict.fromkeys(frame["case"])), key="research_case")
    strengths = frame.loc[frame["case"] == case, "strength"].unique().tolist()
    strength = right.selectbox("Target strength", strengths, key="research_strength")
    selected = frame[(frame["case"] == case) & (frame["strength"] == strength)]
    st.dataframe(selected, hide_index=True, width="stretch")
    st.caption(
        "All service columns are fractions. raw_service and quality_service both measure "
        "attained reference quality service. *_physical_service measures raw service. "
        "*_service_low/high are flow-specific filled/requested volume. Flow cost is the "
        "actual generating-market cost; exposure is squared inventory × time. Excluded "
        "requests remain in the table with their reason."
    )
    matched = selected[selected["status"] == "matched"]
    if not matched.empty:
        figure = Figure(figsize=(8, 3.6), facecolor="#0e1a2b")
        axis = figure.subplots()
        axis.set_facecolor("#0e1a2b")
        x = np.arange(len(matched))
        axis.scatter(x, matched["economic_difference"], color="#40d5bc", label="Forward difference")
        axis.vlines(
            x + 0.12,
            matched["paired_lower"],
            matched["paired_upper"],
            color="#8eb8ff",
            linewidth=2,
            label="Paired marginal 95% interval",
        )
        axis.scatter(x + 0.12, matched["paired_mean"], color="#8eb8ff", s=24, label="Paired mean")
        axis.axhline(0, color="#91a3b7", linewidth=0.8)
        axis.set_xticks(x, [f"{value:.0%}" for value in matched["desired_service"]])
        axis.set_xlabel("Requested matched quality service", color="#dce6f4")
        axis.set_ylabel("Quality minus raw economic value", color="#dce6f4")
        axis.tick_params(colors="#dce6f4")
        for spine in axis.spines.values():
            spine.set_color("#455873")
        legend = axis.legend(fontsize=8, facecolor="#17263b", edgecolor="#455873")
        for label in legend.get_texts():
            label.set_color("#dce6f4")
        figure.tight_layout()
        st.pyplot(figure, width="stretch")
    download(
        "Download filtered matched evidence",
        csv_text(selected.to_dict("records")),
        "matched-evidence.csv",
    )


def estimation_evidence(summary):
    rows = estimation_rows(summary)
    matched = pd.DataFrame(row for row in rows if row["status"] == "matched")
    crossing = next(
        (item for item in summary["break_even_crossings"] if item["kind"] == "sign_change"),
        None,
    )
    first, second, third, fourth = st.columns(4)
    first.metric("True high-flow cost", f"{summary['actual_high_cost']:.4f}")
    if crossing:
        second.metric(
            "Sampled crossing bracket",
            f"{crossing['bracket'][0]:.1f} to {crossing['bracket'][1]:.1f}",
        )
        third.metric("Interpolated crossing", f"{crossing['interpolated_estimate']:.4f}")
        fourth.metric(
            "Crossing estimation error",
            f"{crossing['interpolated_estimate'] - summary['actual_high_cost']:+.4f}",
        )
    else:
        second.metric("Sampled crossing bracket", "None")
        third.metric("Interpolated crossing", "Not available")
        fourth.metric("Crossing estimation error", "Not available")
    st.info(
        "The exact zero at supplied cost 0 is the unit-weight reduction where raw and "
        "quality policies coincide. The interpolated sign change is descriptive, not a "
        "confidence interval or an exact solved threshold."
    )
    st.dataframe(
        matched[
            [
                "estimated_high_cost",
                "estimation_error",
                "pnl_difference",
                "economic_difference",
                "raw_high_flow_service",
                "quality_high_flow_service",
                "pair_error",
            ]
        ],
        hide_index=True,
        width="stretch",
    )
    st.caption(
        "Deterministic forward expectations at matched attained quality service; quality minus raw."
    )


def research():
    st.header("Inspect the preserved research evidence")
    st.markdown("Select a saved study to inspect its assumptions, results and original artifacts.")
    slugs = list(STUDIES)
    slug = st.selectbox(
        "Saved study",
        slugs,
        index=slugs.index("service-frontiers"),
        format_func=lambda name: STUDIES[name]["title"],
        key="research_study",
    )
    study = load_study(ROOT, slug)
    st.caption(f"Source: {study['source']}")
    st.caption(f"Status: {study['status']}")
    summary = study["summary"]
    config_path = ROOT / "results" / slug / "config.json"
    units = summary.get("units")
    if not units and config_path.exists():
        units = json.loads(config_path.read_text()).get("units")
    if units:
        st.caption("Units: " + " · ".join(f"{name}: {value}" for name, value in units.items()))
    else:
        st.caption(f"Units: {summary['price_unit']}; probability and service are fractions.")
    if slug == "service-frontiers":
        st.info(
            "The matched-service comparison uses actual synthetic costs for common offline "
            "calibration, including cost-error cases. Results concern declared target families; "
            "they do not establish globally optimal constrained frontiers or an online "
            "calibration procedure. Neutral, adverse and excluded outcomes are preserved."
        )
        st.subheader("Matched service, economics and uncertainty")
        matched_evidence(summary)
    elif slug == "estimation-robustness":
        st.subheader("Estimation robustness and sampled break-even")
        estimation_evidence(summary)
    figure_tab, notes_tab, data_tab = st.tabs(
        ["Saved figures", "Interpretation", "Data and provenance"]
    )
    with figure_tab:
        if study["figures"]:
            filename = st.selectbox("Saved figure", study["figures"], key=f"figure_{slug}")
            path = artifact_path(ROOT, slug, filename)
            st.image(str(path), caption=f"Preserved figure: {slug}/{filename}", width="stretch")
            download("Download displayed figure", path.read_bytes(), filename, "image/png")
        else:
            st.info("This pack contains tabular evidence without a saved PNG figure.")
    with notes_tab:
        st.markdown(research_notes(study["notes"], slug))
    with data_tab:
        csv_files = [name for name in study["files"] if name.endswith(".csv")]
        if csv_files:
            filename = st.selectbox("Saved table", csv_files, key=f"table_{slug}")
            try:
                frame = pd.read_csv(artifact_path(ROOT, slug, filename), nrows=1000)
            except pd.errors.EmptyDataError:
                st.info("This saved artifact contains no tabular data.")
            else:
                st.dataframe(frame, hide_index=True, width="stretch")
                st.caption(
                    "Preview shows at most 1,000 rows. Download the original artifact for all rows."
                )
        with st.expander("Complete saved summary"):
            st.json(summary)
        filename = st.selectbox("Original artifact", study["files"], key=f"artifact_{slug}")
        download(
            "Download original artifact",
            artifact_path(ROOT, slug, filename).read_bytes(),
            filename,
            "application/octet-stream",
        )
        st.markdown(f"[Open complete result pack]({GITHUB}/tree/main/results/{slug})")


for key, default in (("demo_bundle", None), ("replay_cursor", 0), ("replay_playing", False)):
    if key not in st.session_state:
        st.session_state[key] = default

with st.sidebar:
    st.caption("MTP · RFQ RESEARCH")
    view = st.radio(
        "Explore", ["Overview", "Quote lab", "RFQ replay", "Research evidence"], key="view"
    )
    st.divider()
    st.caption("Logistic execution · Inventory control · Raw service · Quality-adjusted service")
    st.caption("Saved research results and a bounded illustrative replay.")

st.title("RFQ market making")
st.caption("Inventory risk, client service and the economics of flow quality")
{"Overview": overview, "Quote lab": quote_lab, "RFQ replay": replay, "Research evidence": research}[
    view
]()
