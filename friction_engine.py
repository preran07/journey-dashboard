import pandas as pd

def analyze_session(session_row, session_events_df):
    """
    Analyzes a single customer session using behavioral signals and text feedback.
    Returns risk score, risk level, detected friction type, owning team, and signals.
    """
    event_types = session_events_df["event_type"].tolist()
    event_details = " ".join(session_events_df["event_detail"].astype(str).tolist()).lower()
    feedback = str(session_row.get("customer_feedback", "")).lower()
    order_status = str(session_row.get("order_status", "")).lower()

    score = 0
    signals = []
    friction_type = "No Friction"
    assigned_team = "None"

    # 1. Payment Failure Signals
    payment_attempts = event_types.count("payment_attempt")
    if payment_attempts >= 2 or "timeout" in event_details or "failed" in feedback:
        score += 85
        friction_type = "Payment Failure"
        assigned_team = "Operations"
        signals.append(f"{payment_attempts} failed payment attempts / gateway error")

    # 2. Delivery Uncertainty & Hidden Shipping Cost Signals
    elif "shipping_check" in event_types or "cart_remove" in event_types or "shipping" in feedback or "delivery" in feedback:
        score += 78
        friction_type = "Delivery Uncertainty"
        assigned_team = "Marketing"
        signals.append("Abandoned after checking shipping cost or delivery estimate")

    # 3. Unclear Product Information Signals
    elif "compare_product" in event_types or "search_faq" in event_types or "size" in feedback or "warranty" in feedback:
        score += 68
        friction_type = "Unclear Product Info"
        assigned_team = "Product"
        signals.append("Repeated product comparisons / searched missing specs or size info")

    # 4. Post-Purchase Concern Signals
    elif "ticket_opened" in event_types or "support_click" in event_types or "cancel" in feedback:
        score += 74
        friction_type = "Post-Purchase Concern"
        assigned_team = "Support"
        signals.append("Opened return policy or support ticket due to dispatch delay")

    # Bonus risk for high-value carts (>= ₹3,000) or explicit abandonment
    if session_row["cart_value_inr"] >= 3000 and friction_type != "No Friction":
        score = min(100, score + 10)
        signals.append(f"High-value cart at risk (₹{session_row['cart_value_inr']:,})")

    if order_status in ["abandoned", "at_risk_cancellation"] and friction_type != "No Friction":
        score = min(100, score + 5)

    # Assign Risk Level
    if score >= 80:
        risk_level = "High"
    elif score >= 50:
        risk_level = "Medium"
    else:
        risk_level = "Low"
        signals.append("Normal purchase flow completed")

    return {
        "risk_score": score,
        "risk_level": risk_level,
        "detected_friction": friction_type,
        "assigned_team": assigned_team,
        "evidence_signals": " | ".join(signals),
    }

def run_friction_engine():
    sessions_df = pd.read_csv("data/customer_sessions.csv")
    events_df = pd.read_csv("data/journey_events.csv")

    results = []
    for _, row in sessions_df.iterrows():
        s_events = events_df[events_df["session_id"] == row["session_id"]]
        analysis = analyze_session(row, s_events)
        results.append(analysis)

    analysis_df = pd.DataFrame(results)
    final_df = pd.concat([sessions_df, analysis_df], axis=1)
    final_df.to_csv("data/analyzed_sessions.csv", index=False)

    high_risk = final_df[final_df["risk_level"] == "High"]
    revenue_at_risk = final_df[final_df["risk_level"] != "Low"]["cart_value_inr"].sum()

    print(f"Analyzed {len(final_df)} sessions -> saved to data/analyzed_sessions.csv")
    print(f"High-Risk Sessions: {len(high_risk)}")
    print(f"Total Revenue at Risk: ₹{revenue_at_risk:,}")
    print("\nBreakdown by Friction Type:")
    print(final_df["detected_friction"].value_counts())

if __name__ == "__main__":
    run_friction_engine()