import os
import json
import pandas as pd

try:
    from google import genai
    GENAI_AVAILABLE = True
except ImportError:
    GENAI_AVAILABLE = False

def _offline_fallback(session_row):
    """Generates tailored business diagnosis & recovery copy without external API calls."""
    friction = session_row["detected_friction"]
    product = session_row["product_name"]
    cart_val = f"₹{int(session_row['cart_value_inr']):,}"
    user_id = session_row["anon_user_id"]

    templates = {
        "Payment Failure": {
            "root_cause": f"Customer encountered repeated UPI gateway timeouts (Error 504) while trying to pay {cart_val} for {product}, causing checkout anxiety and abandonment.",
            "recovery_action": "Send Direct Backup Payment Link + Zero-Fee COD Option",
            "recovery_message": f"Hi! We noticed your UPI payment for {product} ({cart_val}) didn't go through due to a temporary bank gateway hiccup. No money was deducted. Complete your order in 1 click using our alternate link or choose Cash on Delivery at zero extra fee!",
            "team_note": "Operations: Check UPI gateway latency spike and verify auto-refund status for failed transaction logs.",
        },
        "Delivery Uncertainty": {
            "root_cause": f"Customer abandoned {product} ({cart_val}) at checkout after seeing a wide 7–12 day delivery window and an unexpected ₹199 shipping surcharge.",
            "recovery_action": "Trigger Free Express Shipping Voucher (Code: FASTFREE)",
            "recovery_message": f"Still thinking about {product}? Good news—we've unlocked FREE Express Delivery (guaranteed within 3 days) on your {cart_val} cart! Use code FASTFREE at checkout within the next 4 hours.",
            "team_note": "Marketing: Trigger automated free-shipping incentive for high-intent carts abandoned on shipping-check step.",
        },
        "Unclear Product Info": {
            "root_cause": f"Customer compared 3+ alternatives and searched Q&A for sizing/warranty details on {product} before leaving without adding to cart.",
            "recovery_action": "Send Assisted Product Spec & Size Guide + 7-Day Easy Exchange",
            "recovery_message": f"Need help choosing the right fit/specs for {product}? Here is our quick size & warranty guide—plus every order includes a hassle-free 7-day instant exchange if it's not a perfect match!",
            "team_note": "Product: Add prominent sizing chart and warranty badge above the fold on SKU page.",
        },
        "Post-Purchase Concern": {
            "root_cause": f"Customer checked order tracking 4 times in 24 hours and opened a support ticket because {product} remained stuck in 'Processing' for 3 days.",
            "recovery_action": "Priority Warehouse Dispatch Escalation + Proactive SMS Update",
            "recovery_message": f"Hi! We see your order for {product} ({cart_val}) is taking longer than usual to dispatch. We have prioritized your package with our warehouse team—it ships today, and we've added a ₹150 credit to your account for the wait.",
            "team_note": "Support: Escalate order ID to fulfillment hub and close ticket once tracking link updates.",
        },
    }

    result = templates.get(friction, {
        "root_cause": "Customer completed the purchase smoothly with no detectable friction signals.",
        "recovery_action": "No Recovery Needed — Send Post-Purchase Loyalty Thank You",
        "recovery_message": f"Thank you for ordering {product}! Your order is confirmed.",
        "team_note": "None: Healthy conversion journey.",
    })
    result["engine_used"] = "Smart Heuristic Engine (Offline Ready)"
    return result

def generate_recovery_plan(session_row, session_events_df, api_key=""):
    """
    Uses Gemini API if an api_key is provided; falls back gracefully to offline engine.
    """
    key = api_key.strip() or os.environ.get("GEMINI_API_KEY", "").strip()
    if not key or not GENAI_AVAILABLE or session_row["detected_friction"] == "No Friction":
        return _offline_fallback(session_row)

    timeline_text = "\n".join(
        f"- Step {r['step']} [{r['event_type']}]: {r['event_detail']}"
        for _, r in session_events_df.iterrows()
    )

    prompt = f"""
You are an AI Customer Journey Friction & Recovery Assistant for an e-commerce platform.
Analyze this customer session and return ONLY valid JSON with keys:
"root_cause", "recovery_action", "recovery_message", "team_note".

Session Details:
- Product: {session_row['product_name']} (₹{session_row['cart_value_inr']})
- Detected Friction: {session_row['detected_friction']} (Risk Score: {session_row['risk_score']}/100)
- Assigned Team: {session_row['assigned_team']}
- Customer Feedback/Chat: "{session_row['customer_feedback']}"
- Journey Timeline:
{timeline_text}

Keep each field concise, practical, and tailored to Indian e-commerce.
"""

    try:
        client = genai.Client(api_key=key)
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
        )
        raw = response.text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        parsed = json.loads(raw)
        parsed["engine_used"] = "Gemini 2.5 Flash AI"
        return parsed
    except Exception:
        return _offline_fallback(session_row)

if __name__ == "__main__":
    sessions = pd.read_csv("data/analyzed_sessions.csv")
    events = pd.read_csv("data/journey_events.csv")
    sample = sessions[sessions["risk_level"] == "High"].iloc[0]
    sample_events = events[events["session_id"] == sample["session_id"]]

    plan = generate_recovery_plan(sample, sample_events)
    print(f"Tested Session: {sample['session_id']} | Friction: {sample['detected_friction']}")
    print("Root Cause:", plan["root_cause"])
    print("Action:", plan["recovery_action"])
    print("Message:", plan["recovery_message"])