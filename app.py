"""
B2B Order Intake & Processing — Interactive Demo Dashboard
==========================================================
Run: streamlit run app.py
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import streamlit as st

# Import pipeline logic from main.py
from main import (
    load_customers,
    load_inventory,
    match_customer,
    check_credit,
    check_inventory,
    calculate_order_total,
    build_erp_order,
    mock_extract_order,
    extract_order_with_claude,
    SAMPLE_EMAILS,
)

# ---------------------------------------------------------------------------
# Page Config
# ---------------------------------------------------------------------------

st.set_page_config(
    page_title="B2B Order Automation — AI Demo",
    page_icon="📦",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# Custom CSS
# ---------------------------------------------------------------------------

st.markdown("""
<style>
    .stMetric > div {border: 1px solid #e0e0e0; border-radius: 8px; padding: 12px;}
    .step-header {
        font-size: 1.1rem;
        font-weight: 600;
        margin-bottom: 0.5rem;
        padding: 8px 12px;
        border-radius: 6px;
    }
    .step-pass {background-color: #d4edda; color: #155724;}
    .step-fail {background-color: #f8d7da; color: #721c24;}
    .step-warn {background-color: #fff3cd; color: #856404;}
    .step-info {background-color: #d1ecf1; color: #0c5460;}
    .pipeline-flow {
        text-align: center;
        padding: 10px;
        font-size: 0.9rem;
        color: #666;
    }
</style>
""", unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------

with st.sidebar:
    st.title("B2B Order Automation")
    st.caption("AI-Powered Demo")
    st.divider()

    st.subheader("Configuration")
    use_live_ai = st.toggle("Use live Claude API", value=False, help="Requires ANTHROPIC_API_KEY env var")

    st.divider()
    st.subheader("How It Works")
    st.markdown("""
    1. **Select** an email order
    2. **Watch** AI extract structured data
    3. **See** automated validation checks
    4. **Review** the ERP-ready order

    The system handles:
    - Unstructured email parsing
    - Customer matching (CRM)
    - Credit limit checks (ERP)
    - Inventory validation (WMS)
    - Exception routing
    """)

    st.divider()
    st.caption("Built for: B2B Order & Invoice Automation")
    st.caption("Stack: Python + Claude API + n8n")

# ---------------------------------------------------------------------------
# Load Data
# ---------------------------------------------------------------------------

@st.cache_data
def get_emails():
    with open(SAMPLE_EMAILS) as f:
        return json.load(f)

@st.cache_data
def get_customers():
    return load_customers()

@st.cache_data
def get_products():
    return load_inventory()

emails = get_emails()
customers = get_customers()
products = get_products()

# ---------------------------------------------------------------------------
# Header
# ---------------------------------------------------------------------------

st.title("B2B Order Intake & Processing")
st.markdown("**AI-powered automation** that converts unstructured email orders into validated, ERP-ready orders in seconds.")

# Pipeline flow visualization
st.markdown(
    '<div class="pipeline-flow">'
    "Email Inbox &rarr; AI Extraction (Claude) &rarr; Customer Match &rarr; "
    "Credit Check &rarr; Inventory Check &rarr; ERP Order / Exception Routing"
    "</div>",
    unsafe_allow_html=True,
)
st.divider()

# ---------------------------------------------------------------------------
# Email Selection
# ---------------------------------------------------------------------------

col_select, col_info = st.columns([2, 1])

with col_select:
    email_options = {f"{e['subject']} — {e['from']}": i for i, e in enumerate(emails)}
    selected_label = st.selectbox("Select an incoming B2B order email:", list(email_options.keys()))
    selected_idx = email_options[selected_label]
    email = emails[selected_idx]

with col_info:
    st.metric("Emails in Queue", len(emails))
    st.metric("Customers in CRM", len(customers))
    st.metric("Products in Catalog", len(products))

# Show email content
with st.expander("View Raw Email", expanded=True):
    st.markdown(f"**From:** `{email['from']}`")
    st.markdown(f"**Subject:** {email['subject']}")
    st.divider()
    st.text(email["body"])

# ---------------------------------------------------------------------------
# Process Button
# ---------------------------------------------------------------------------

if st.button("Process Order", type="primary", use_container_width=True):

    # -----------------------------------------------------------------------
    # Step 1: AI Extraction
    # -----------------------------------------------------------------------
    with st.status("Step 1/5: AI Order Extraction...", expanded=True) as status:
        st.write("Sending email to Claude API for structured extraction...")
        time.sleep(0.8)  # Simulate API call timing

        if use_live_ai:
            extracted = extract_order_with_claude(email["body"], email["from"], email["subject"])
            if not extracted:
                extracted = mock_extract_order(email)
                st.warning("Claude API unavailable — using mock extraction")
            else:
                st.success("Live Claude API extraction complete")
        else:
            extracted = mock_extract_order(email)
            st.info("Using mock extraction (toggle 'Use live Claude API' in sidebar for real AI)")

        status.update(label="Step 1/5: AI Extraction Complete", state="complete")

    # Show extraction results
    st.subheader("1. AI-Extracted Order Data")
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Customer", extracted["customer_name"][:25])
    col2.metric("PO Number", extracted["po_number"] or "Not provided")
    col3.metric("New Customer", "YES" if extracted["is_new_customer"] else "No")
    total_items = sum(len(a["line_items"]) for a in extracted["delivery_addresses"])
    col4.metric("Line Items", total_items)

    with st.expander("View full extraction JSON"):
        st.json(extracted)

    st.divider()

    # -----------------------------------------------------------------------
    # Step 2: Customer Matching
    # -----------------------------------------------------------------------
    with st.status("Step 2/5: Customer Matching...", expanded=True) as status:
        time.sleep(0.5)
        customer = match_customer(extracted, customers)

        if customer:
            st.success(f"Matched: **{customer['name']}** ({customer['id']})")
            status.update(label="Step 2/5: Customer Matched", state="complete")
        elif extracted["is_new_customer"]:
            st.warning(f"New customer: **{extracted['customer_name']}** — flagged for manual setup")
            status.update(label="Step 2/5: New Customer Flagged", state="complete")
        else:
            st.error(f"Customer not found: **{extracted['customer_name']}**")
            status.update(label="Step 2/5: Customer Not Found", state="error")

    st.subheader("2. Customer Match")
    if customer:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Customer ID", customer["id"])
        c2.metric("Credit Limit", f"${customer['credit_limit']:,.0f}")
        c3.metric("Outstanding", f"${customer['outstanding_balance']:,.0f}")
        c4.metric("Payment Terms", customer["payment_terms"])
    else:
        st.info(f"Customer: {extracted['customer_name']} — {'New customer' if extracted['is_new_customer'] else 'Not found in CRM'}")

    st.divider()

    # -----------------------------------------------------------------------
    # Step 3: Inventory Check
    # -----------------------------------------------------------------------
    with st.status("Step 3/5: Checking Inventory...", expanded=True) as status:
        time.sleep(0.6)

        all_line_items = [
            item for addr in extracted["delivery_addresses"] for item in addr["line_items"]
        ]
        sku_totals = {}
        for item in all_line_items:
            sku = item["sku"]
            if sku in sku_totals:
                sku_totals[sku]["quantity"] += item["quantity"]
            else:
                sku_totals[sku] = {**item}

        inventory_results = check_inventory(list(sku_totals.values()), products)
        order_total = calculate_order_total(inventory_results)

        issues = [r for r in inventory_results if r["status"] not in ("IN_STOCK",)]
        if not issues:
            st.success("All items in stock")
            status.update(label="Step 3/5: Inventory OK", state="complete")
        else:
            st.warning(f"{len(issues)} item(s) with stock issues")
            status.update(label=f"Step 3/5: {len(issues)} Stock Issue(s)", state="complete")

    st.subheader("3. Inventory Check")

    # Build inventory table
    inv_data = []
    for r in inventory_results:
        status_emoji = {
            "IN_STOCK": "In Stock",
            "LOW_STOCK_WARNING": "Low Stock",
            "PARTIAL_STOCK": "Partial",
            "SKU_NOT_FOUND": "Not Found",
        }
        inv_data.append({
            "SKU": r["sku"],
            "Product": r["description"],
            "Requested": r["requested"],
            "Available": r["available"],
            "Status": status_emoji.get(r["status"], r["status"]),
            "Line Total": f"${r.get('line_total', 0):,.2f}",
        })

    st.dataframe(inv_data, use_container_width=True, hide_index=True)
    st.metric("Order Total", f"${order_total:,.2f}")

    st.divider()

    # -----------------------------------------------------------------------
    # Step 4: Credit Check
    # -----------------------------------------------------------------------
    with st.status("Step 4/5: Running Credit Check...", expanded=True) as status:
        time.sleep(0.4)
        credit_check = None
        if customer and not extracted["is_new_customer"]:
            credit_check = check_credit(customer, order_total)
            if credit_check["approved"]:
                st.success(f"Credit approved — ${credit_check['available_credit']:,.2f} available")
                status.update(label="Step 4/5: Credit Approved", state="complete")
            else:
                st.error(f"Credit declined: {credit_check['reason']}")
                status.update(label="Step 4/5: Credit Declined", state="error")
        else:
            reason = "new customer" if extracted["is_new_customer"] else "customer not found"
            st.info(f"Credit check skipped — {reason}")
            status.update(label=f"Step 4/5: Skipped ({reason})", state="complete")

    st.subheader("4. Credit Check")
    if credit_check:
        cc1, cc2, cc3 = st.columns(3)
        cc1.metric("Available Credit", f"${credit_check['available_credit']:,.2f}")
        cc2.metric("Order Total", f"${credit_check['order_total']:,.2f}")
        cc3.metric("Status", "APPROVED" if credit_check["approved"] else "DECLINED")
    else:
        st.info("Skipped — requires manual credit assessment")

    st.divider()

    # -----------------------------------------------------------------------
    # Step 5: ERP Order
    # -----------------------------------------------------------------------
    with st.status("Step 5/5: Building ERP Order...", expanded=True) as status:
        time.sleep(0.5)
        erp_order = build_erp_order(extracted, customer, credit_check, inventory_results, order_total)

        if erp_order["requires_human_review"]:
            st.warning(f"Order routed to human review — {len(erp_order['exceptions'])} exception(s)")
            status.update(label="Step 5/5: Routed to Review", state="complete")
        else:
            st.success("Order ready for automatic fulfillment!")
            status.update(label="Step 5/5: Ready for Fulfillment", state="complete")

    st.subheader("5. Final Order")

    # Order header metrics
    o1, o2, o3, o4 = st.columns(4)
    o1.metric("Order ID", erp_order["order_id"])
    o2.metric("Status", erp_order["status"].replace("_", " "))
    o3.metric("Total", f"${erp_order['order_total']:,.2f}")
    o4.metric("Next Action", erp_order["next_action"].replace("_", " "))

    # Exceptions
    if erp_order["exceptions"]:
        st.subheader("Exceptions")
        for exc in erp_order["exceptions"]:
            severity_type = {
                "HIGH": "error",
                "MEDIUM": "warning",
                "LOW": "info",
            }
            getattr(st, severity_type.get(exc["severity"], "info"))(
                f"**[{exc['severity']}] {exc['type']}:** {exc['message']}  \n"
                f"Action: {exc['action']}"
            )

    # Full order JSON
    with st.expander("View full ERP order JSON"):
        st.json(erp_order)

    # -----------------------------------------------------------------------
    # Production Next Steps
    # -----------------------------------------------------------------------
    st.divider()
    st.subheader("What Happens Next (Production)")

    if not erp_order["requires_human_review"]:
        st.markdown("""
        | Step | Action | System |
        |------|--------|--------|
        | 1 | Create order in ERP | REST API (SAP/Dynamics/Exact) |
        | 2 | Generate warehouse pick list | WMS API |
        | 3 | Send confirmation email | n8n + SMTP |
        | 4 | Update inventory levels | ERP API |
        | 5 | Trigger PO for low-stock items | n8n workflow |
        """)
    else:
        st.markdown("""
        | Step | Action | System |
        |------|--------|--------|
        | 1 | Alert sent to review queue | Slack / n8n webhook |
        | 2 | Human reviews exceptions | Dashboard |
        | 3 | Approve / modify / reject | Manual decision |
        | 4 | If approved → create ERP order | REST API |
        """)

# ---------------------------------------------------------------------------
# Architecture Tab (always visible)
# ---------------------------------------------------------------------------

st.divider()

with st.expander("System Architecture", expanded=False):
    st.markdown("""
    ```
    Email Inbox (IMAP / Webhook)
         |
         v
    AI Order Extraction (Claude API)
         |
         v
    Customer Match ──── New? ──> Flag for Manual Review
         |
         v
    Credit Check (ERP API)
         |
         v
    Inventory Check (WMS API)
         |
         ├── All OK ──> Create ERP Order ──> Warehouse + Email + Inventory
         |
         └── Issues ──> Exception Handler ──> Human Review Queue
    ```

    **Tech Stack:** Python + Claude API + n8n + REST APIs (ERP/WMS/SMTP)

    **Modules:**
    1. **Order Intake** (this demo) — Email parsing + validation
    2. **Invoice Generation** — Auto-invoice on shipment
    3. **Payment Reconciliation** — Bank matching + dunning
    4. **Supplier Verification** — 3-way match + discrepancy flagging
    """)
