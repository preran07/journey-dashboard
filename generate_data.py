import os
import random
from datetime import datetime, timedelta
import pandas as pd

os.makedirs("data", exist_ok=True)
random.seed(42)

PRODUCTS = [
    {"id": "P101", "name": "Wireless ANC Headphones", "category": "Electronics", "price": 4499},
    {"id": "P102", "name": "Handcrafted Leather Jooti", "category": "Footwear", "price": 1899},
    {"id": "P103", "name": "Smart Fitness Watch Pro", "category": "Wearables", "price": 3299},
    {"id": "P104", "name": "Ergonomic Laptop Stand", "category": "Accessories", "price": 1499},
    {"id": "P105", "name": "Cotton Kurta Set", "category": "Apparel", "price": 2599},
]

SCENARIOS = [
    {
        "scenario": "Payment Failure",
        "events": [
            ("page_view", "Viewed product details"),
            ("add_to_cart", "Added item to cart"),
            ("checkout_start", "Entered shipping address"),
            ("payment_attempt", "UPI payment initiated - Timeout Error 504"),
            ("payment_attempt", "UPI retry failed - Bank gateway error"),
            ("session_exit", "Abandoned at payment screen"),
        ],
        "chat_snippet": "My UPI payment failed twice and money almost got debited. Not trying again.",
        "order_status": "abandoned",
    },
    {
        "scenario": "Delivery Uncertainty",
        "events": [
            ("page_view", "Viewed product details"),
            ("add_to_cart", "Added item to cart"),
            ("checkout_start", "Checked pincode delivery estimate"),
            ("shipping_check", "Delivery shows '7-12 business days' + ₹199 shipping fee"),
            ("cart_remove", "Removed item after viewing shipping cost"),
            ("session_exit", "Exited checkout page"),
        ],
        "chat_snippet": "I need this before Friday but the checkout page doesn't show an exact delivery date, plus extra shipping charge!",
        "order_status": "abandoned",
    },
    {
        "scenario": "Unclear Product Info",
        "events": [
            ("page_view", "Viewed product details"),
            ("compare_product", "Compared with 3 similar items"),
            ("scroll_specs", "Checked size chart and specifications repeatedly"),
            ("search_faq", "Searched 'warranty' and 'size fit' in Q&A"),
            ("session_exit", "Left product page without adding to cart"),
        ],
        "chat_snippet": "Is this true to size? The product description has no sizing chart or material details.",
        "order_status": "bounced",
    },
    {
        "scenario": "Post-Purchase Concern",
        "events": [
            ("order_placed", "Completed checkout successfully"),
            ("order_track", "Checked tracking 4 times in 24 hours"),
            ("support_click", "Opened return & refund policy page"),
            ("ticket_opened", "Submitted support ticket for delayed dispatch"),
        ],
        "chat_snippet": "Order has been stuck on 'Processing' for 3 days. Should I just cancel it?",
        "order_status": "at_risk_cancellation",
    },
    {
        "scenario": "Smooth Purchase",
        "events": [
            ("page_view", "Viewed product details"),
            ("add_to_cart", "Added item to cart"),
            ("checkout_start", "Entered shipping address"),
            ("payment_success", "Paid via UPI seamlessly"),
            ("order_placed", "Order confirmed"),
        ],
        "chat_snippet": "",
        "order_status": "completed",
    },
]

def generate_dataset(num_sessions=30):
    sessions = []
    events = []
    base_time = datetime.now() - timedelta(hours=12)

    for i in range(1, num_sessions + 1):
        session_id = f"SES-{1000 + i}"
        anon_user_id = f"USR-ANON-{random.randint(10000, 99999)}"
        product = random.choice(PRODUCTS)
        scenario = random.choices(SCENARIOS, weights=[25, 25, 20, 15, 15], k=1)[0]
        qty = random.randint(1, 2)
        cart_value = product["price"] * qty
        start_time = base_time + timedelta(minutes=random.randint(5, 700))

        sessions.append({
            "session_id": session_id,
            "anon_user_id": anon_user_id,
            "product_id": product["id"],
            "product_name": product["name"],
            "category": product["category"],
            "cart_value_inr": cart_value,
            "order_status": scenario["order_status"],
            "customer_feedback": scenario["chat_snippet"],
            "session_start": start_time.strftime("%Y-%m-%d %H:%M:%S"),
            "true_scenario_label": scenario["scenario"],
        })

        current_time = start_time
        for step_num, (event_type, detail) in enumerate(scenario["events"], start=1):
            current_time += timedelta(seconds=random.randint(25, 180))
            events.append({
                "session_id": session_id,
                "step": step_num,
                "timestamp": current_time.strftime("%Y-%m-%d %H:%M:%S"),
                "event_type": event_type,
                "event_detail": detail,
            })

    sessions_df = pd.DataFrame(sessions)
    events_df = pd.DataFrame(events)

    sessions_df.to_csv("data/customer_sessions.csv", index=False)
    events_df.to_csv("data/journey_events.csv", index=False)
    print(f"Generated {len(sessions_df)} sessions and {len(events_df)} journey events in ./data/")

if __name__ == "__main__":
    generate_dataset(30)