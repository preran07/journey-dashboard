import os
import random
from datetime import datetime, timedelta
import pandas as pd
import plotly.express as px
import streamlit as st

from generate_data import PRODUCTS, SCENARIOS, generate_dataset
from friction_engine import analyze_session, run_friction_engine
from ai_assistant import generate_recovery_plan

st.set_page_config(
    page_title="JourneyPulse AI | Customer Friction & Recovery",
    page_icon="🛡️",
    layout="wide",
)

# Ensure initial data exists
if not os.path.exists("data/analyzed_sessions.csv") or not os.path.exists("data/journey_events.csv"):
    generate_dataset(30)
    run_friction_engine()

# Initialize Session State
if "sessions_df" not in st.session_state:
    df = pd.read_csv("data/analyzed_sessions.csv")
    df["recovery_status"] = df["detected_friction"].apply(
        lambda x: "No Action Needed" if x == "No Friction" else "Pending"
    )
    st.session_state.sessions_df = df

if "events_df" not in st.session_state:
    st.session_state.events_df = pd.read_csv("data/journey_events.csv")

if "selected_session_id" not in st.session_state:
    high_risk = st.session_state.sessions_df[st.session_state.sessions_df["risk_level"] == "High"]
    st.session_state.selected_session_id = (
        high_risk.iloc[0]["session_id"]
        if not high_risk.empty
        else st.session_state.sessions_df.iloc[0]["session_id"]
    )


def inject_live_friction(scenario_name):
    """Simulates a real-time customer friction session and scores it immediately."""
    scenario = next(s for s in SCENARIOS if s["scenario"] == scenario_name)
    product = random.choice(PRODUCTS)
    next_num = 1001 + len(st.session_state.sessions_df)
    new_session_id = f"SES-{next_num}"
    anon_user_id = f"USR-ANON-{random.randint(10000, 99999)}"
    cart_value = product["price"] * random.randint(1, 2)
    now = datetime.now()

    new_events = []
    curr = now
    for step_num, (ev_type, ev_detail) in enumerate(scenario["events"], start=1):
        curr += timedelta(seconds=20)
        new_events.append({
            "session_id": new_session_id,
            "step": step_num,
            "timestamp": curr.strftime("%Y-%m-%d %H:%M:%S"),
            "event_type": ev_type,
            "event_detail": ev_detail,
        })
    new_events_df = pd.DataFrame(new_events)

    raw_session = {
        "session_id": new_session_id,
        "anon_user_id": anon_user_id,
        "product_id": product["id"],
        "product_name": product["name"],
        "category": product["category"],
        "cart_value_inr": cart_value,
        "order_status": scenario["order_status"],
        "customer_feedback": scenario["chat_snippet"],
        "session_start": now.strftime("%Y-%m-%d %H:%M:%S"),
        "true_scenario_label": scenario["scenario"],
    }

    analysis = analyze_session(raw_session, new_events_df)
    raw_session.update(analysis)
    raw_session["recovery_status"] = "Pending"

    st.session_state.sessions_df = pd.concat(
        [pd.DataFrame([raw_session]), st.session_state.sessions_df], ignore_index=True
    )
    st.session_state.events_df = pd.concat(
        [st.session_state.events_df, new_events_df], ignore_index=True
    )
    st.session_state.selected_session_id = new_session_id


# --- SIDEBAR CONTROLS ---
with st.sidebar:
    st.title("🛡️ JourneyPulse AI")
    st.caption("Customer Journey Friction Detection & Recovery Assistant")
    st.divider()

    st.subheader("⚡ Live Demo Simulator")
    sim_choice = st.selectbox(
        "Choose friction scenario to inject:",
        ["Payment Failure", "Delivery Uncertainty", "Unclear Product Info", "Post-Purchase Concern"],
    )
    if st.button("Simulate Live Customer Friction", type="primary", width="stretch"):
        inject_live_friction(sim_choice)
        st.toast(f"New {sim_choice} alert detected!", icon="🚨")

    st.divider()
    st.subheader("🔍 Queue Filters")
    team_filter = st.selectbox(
        "Route by Team:",
        ["All Teams", "Operations", "Marketing", "Product", "Support"],
    )
    risk_filter = st.multiselect(
        "Risk Level:",
        ["High", "Medium", "Low"],
        default=["High", "Medium", "Low"],
    )

    st.divider()
    st.subheader("🤖 AI Engine Settings")
    gemini_key = st.text_input(
        "Gemini API Key (Optional)",
        type="password",
        help="Leave blank to use the built-in Smart Heuristic Engine (works offline).",
    )
    if gemini_key.strip():
        st.success("Gemini 2.5 Flash Live Mode Ready")
    else:
        st.info("Offline Smart Engine Active (Demo-Safe)")

    if st.button("Reset Dataset", width="stretch"):
        generate_dataset(30)
        run_friction_engine()
        df = pd.read_csv("data/analyzed_sessions.csv")
        df["recovery_status"] = df["detected_friction"].apply(
            lambda x: "No Action Needed" if x == "No Friction" else "Pending"
        )
        st.session_state.sessions_df = df
        st.session_state.events_df = pd.read_csv("data/journey_events.csv")
        st.rerun()


# --- MAIN DASHBOARD ---
st.title("Customer Journey Friction & Recovery Command Center")
st.markdown("Detecting hidden drop-off causes across clickstream, payment logs, and customer feedback.")

sessions_df = st.session_state.sessions_df
events_df = st.session_state.events_df

# Executive KPIs
friction_sessions = sessions_df[sessions_df["detected_friction"] != "No Friction"]
pending_friction = friction_sessions[friction_sessions["recovery_status"] == "Pending"]
recovered_sessions = friction_sessions[friction_sessions["recovery_status"] == "Recovered ✅"]

total_alerts = len(pending_friction)
high_risk_count = len(pending_friction[pending_friction["risk_level"] == "High"])
revenue_at_risk = int(pending_friction["cart_value_inr"].sum())
revenue_recovered = int(recovered_sessions["cart_value_inr"].sum())

k1, k2, k3, k4 = st.columns(4)
k1.metric("Active Friction Alerts", f"{total_alerts}", delta=f"{len(recovered_sessions)} recovered")
k2.metric("High-Risk Sessions", f"{high_risk_count}", delta="Immediate action", delta_color="inverse")
k3.metric("Revenue at Risk", f"₹{revenue_at_risk:,}")
k4.metric("Revenue Recovered", f"₹{revenue_recovered:,}", delta="Live recovery impact")

st.divider()

# Analytics Charts Row
c1, c2 = st.columns(2)
with c1:
    st.subheader("Revenue at Risk by Friction Cause")
    if not friction_sessions.empty:
        by_friction = (
            friction_sessions.groupby("detected_friction", as_index=False)["cart_value_inr"]
            .sum()
            .sort_values("cart_value_inr", ascending=False)
        )
        fig_bar = px.bar(
            by_friction,
            x="detected_friction",
            y="cart_value_inr",
            color="detected_friction",
            labels={"detected_friction": "Friction Type", "cart_value_inr": "Cart Value (₹)"},
            text_auto=True,
        )
        fig_bar.update_layout(showlegend=False, height=300, margin=dict(t=20, b=20, l=20, r=20))
        st.plotly_chart(fig_bar, width="stretch")

with c2:
    st.subheader("Cross-Team Issue Routing")
    routed = friction_sessions[friction_sessions["assigned_team"] != "None"]
    if not routed.empty:
        by_team = routed.groupby("assigned_team", as_index=False)["session_id"].count()
        by_team.rename(columns={"session_id": "alerts"}, inplace=True)
        fig_pie = px.pie(
            by_team,
            names="assigned_team",
            values="alerts",
            hole=0.45,
        )
        fig_pie.update_layout(height=300, margin=dict(t=20, b=20, l=20, r=20))
        st.plotly_chart(fig_pie, width="stretch")

st.divider()

# Filter Live Risk Queue
filtered_df = sessions_df[sessions_df["risk_level"].isin(risk_filter)]
if team_filter != "All Teams":
    filtered_df = filtered_df[filtered_df["assigned_team"] == team_filter]

filtered_df = filtered_df.sort_values(by="risk_score", ascending=False)

st.subheader(f"📋 Live Customer Risk Queue ({len(filtered_df)} sessions)")
display_cols = [
    "session_id",
    "anon_user_id",
    "product_name",
    "cart_value_inr",
    "risk_score",
    "risk_level",
    "detected_friction",
    "assigned_team",
    "recovery_status",
]
st.dataframe(
    filtered_df[display_cols],
    width="stretch",
    hide_index=True,
    column_config={
        "session_id": "Session ID",
        "anon_user_id": "Customer (Anon)",
        "product_name": "Product",
        "cart_value_inr": st.column_config.NumberColumn("Cart Value", format="₹%d"),
        "risk_score": st.column_config.ProgressColumn("Risk Score", min_value=0, max_value=100, format="%d"),
        "risk_level": "Risk",
        "detected_friction": "Friction Cause",
        "assigned_team": "Owner Team",
        "recovery_status": "Status",
    },
)

st.divider()

# Deep-Dive Inspector & Recovery Action Panel
st.subheader("🔎 Journey Deep-Dive & AI Recovery Assistant")

if filtered_df.empty:
    st.info("No sessions match the selected filters. Adjust the filters in the sidebar.")
else:
    session_options = filtered_df["session_id"].tolist()
    default_idx = (
        session_options.index(st.session_state.selected_session_id)
        if st.session_state.selected_session_id in session_options
        else 0
    )
    chosen_id = st.selectbox(
        "Select a customer session to inspect:",
        session_options,
        index=default_idx,
        format_func=lambda sid: (
            f"{sid} — {filtered_df[filtered_df['session_id'] == sid].iloc[0]['detected_friction']} "
            f"(Risk: {filtered_df[filtered_df['session_id'] == sid].iloc[0]['risk_score']}/100 | "
            f"₹{int(filtered_df[filtered_df['session_id'] == sid].iloc[0]['cart_value_inr']):,})"
        ),
    )
    st.session_state.selected_session_id = chosen_id

    sel_row = sessions_df[sessions_df["session_id"] == chosen_id].iloc[0]
    sel_events = events_df[events_df["session_id"] == chosen_id].sort_values("step")
    plan = generate_recovery_plan(sel_row, sel_events, api_key=gemini_key)

    left_col, right_col = st.columns([1, 1.2])

    with left_col:
        st.markdown(f"**Session:** `{sel_row['session_id']}` | **User:** `{sel_row['anon_user_id']}`")
        st.markdown(
            f"**Product:** {sel_row['product_name']} (`₹{int(sel_row['cart_value_inr']):,}`) | "
            f"**Team:** `{sel_row['assigned_team']}`"
        )

        feedback_text = sel_row.get("customer_feedback", "")
        if pd.notna(feedback_text) and str(feedback_text).strip():
            st.warning(f"💬 **Customer Feedback / Chat:** \"{feedback_text}\"")

        st.markdown("**Chronological Journey Timeline:**")
        for _, ev in sel_events.iterrows():
            icon = "🔴" if any(k in ev["event_type"] for k in ["exit", "remove", "ticket"]) else (
                "⚠️" if "attempt" in ev["event_type"] or "shipping" in ev["event_type"] else "🟢"
            )
            st.markdown(f"{icon} **Step {ev['step']}** (`{ev['timestamp'].split(' ')[1]}`) — {ev['event_detail']}")

    with right_col:
        st.caption(f"Powered by: {plan['engine_used']}")
        st.error(f"**AI Root-Cause Diagnosis:**\n\n{plan['root_cause']}")
        st.info(f"**Recommended Action:** {plan['recovery_action']}\n\n**Routing Note:** {plan['team_note']}")

        edited_msg = st.text_area(
            "Personalized Customer Recovery Message (Editable):",
            value=plan["recovery_message"],
            height=115,
            key=f"msg_{chosen_id}",
        )

        if sel_row["detected_friction"] == "No Friction":
            st.success("Healthy purchase completed — no recovery action required.")
        elif sel_row["recovery_status"] == "Recovered ✅":
            st.success("✅ Recovery action already dispatched and cart revenue recovered!")
        else:
            approved = st.checkbox(
                "Human-in-the-Loop Approval: Confirm offer/message before sending",
                value=True,
                key=f"approve_{chosen_id}",
            )
            if st.button(
                "🚀 Trigger Recovery Action",
                type="primary",
                disabled=not approved,
                width="stretch",
            ):
                idx = st.session_state.sessions_df[
                    st.session_state.sessions_df["session_id"] == chosen_id
                ].index[0]
                st.session_state.sessions_df.at[idx, "recovery_status"] = "Recovered ✅"
                st.rerun()