#!/usr/bin/env python3
"""
B2B Order Intake & Processing — AI-Powered Demo
================================================
Parses unstructured B2B email orders using Claude API, matches customers,
checks credit limits and inventory, then creates structured ERP-ready orders.

Usage:
    python main.py                          # Process all sample emails
    python main.py --email sample_data/sample_emails.json --index 0  # Process one email
    python main.py --mock                   # Run with mock AI extraction (no API key needed)
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

SAMPLE_EMAILS = Path(__file__).parent / "sample_data" / "sample_emails.json"
CUSTOMERS_DB = Path(__file__).parent / "sample_data" / "customers.json"
INVENTORY_DB = Path(__file__).parent / "sample_data" / "inventory.json"
OUTPUT_DIR = Path(__file__).parent / "output"

EXTRACTION_PROMPT = """You are a B2B order extraction agent. Parse the following email and extract structured order data.

Return ONLY valid JSON with this exact schema:
{
  "customer_name": "string — company name from the email",
  "contact_name": "string — person who sent the email",
  "contact_email": "string — sender email",
  "po_number": "string or null — purchase order number if mentioned",
  "payment_terms": "string or null — e.g. Net 30, Net 60",
  "is_new_customer": boolean,
  "vat_id": "string or null",
  "requested_delivery_date": "YYYY-MM-DD or null",
  "delivery_addresses": [
    {
      "label": "string — location name or 'Primary'",
      "address": "string — full delivery address",
      "line_items": [
        {
          "sku": "string or null — product code if mentioned",
          "description": "string — product description",
          "quantity": number
        }
      ]
    }
  ],
  "notes": "string — any special instructions or context"
}

Rules:
- Extract SKUs exactly as written (e.g., BEV-COLA-330, GT-ORG-100)
- If SKU is not explicitly given but a product name is, set sku to null and fill description
- If multiple delivery addresses, group line items by address
- If single address, put all items under one delivery address
- Capture PO numbers in any format
- Flag new customers explicitly

EMAIL:
"""


# ---------------------------------------------------------------------------
# Data Loaders (simulating ERP/CRM API calls)
# ---------------------------------------------------------------------------

def load_customers():
    """Load customer database (simulates CRM API call)."""
    with open(CUSTOMERS_DB) as f:
        return json.load(f)["customers"]


def load_inventory():
    """Load inventory database (simulates WMS/ERP API call)."""
    with open(INVENTORY_DB) as f:
        return json.load(f)["products"]


# ---------------------------------------------------------------------------
# AI Extraction (Claude API or mock)
# ---------------------------------------------------------------------------

def extract_order_with_claude(email_body: str, email_from: str, email_subject: str) -> dict:
    """Use Claude API to extract structured order data from email."""
    try:
        import anthropic
    except ImportError:
        print("  [!] anthropic package not installed. Run: pip install anthropic")
        print("  [!] Falling back to mock extraction.")
        return None

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        print("  [!] ANTHROPIC_API_KEY not set. Falling back to mock extraction.")
        return None

    client = anthropic.Anthropic(api_key=api_key)

    full_prompt = f"{EXTRACTION_PROMPT}\nFrom: {email_from}\nSubject: {email_subject}\n\n{email_body}"

    message = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=2000,
        messages=[{"role": "user", "content": full_prompt}],
    )

    response_text = message.content[0].text.strip()
    # Strip markdown code fences if present
    if response_text.startswith("```"):
        lines = response_text.split("\n")
        response_text = "\n".join(lines[1:-1])

    return json.loads(response_text)


def mock_extract_order(email: dict) -> dict:
    """Mock extraction for demo without API key."""
    mock_results = {
        "email_001": {
            "customer_name": "Freshfields Retail Ltd",
            "contact_name": "Sarah Mitchell",
            "contact_email": "orders@freshfields-retail.co.uk",
            "po_number": "FF-2026-0412",
            "payment_terms": "Net 30",
            "is_new_customer": False,
            "vat_id": None,
            "requested_delivery_date": "2026-03-25",
            "delivery_addresses": [
                {
                    "label": "Primary",
                    "address": "Unit 4, Riverside Business Park, Manchester, M1 2AB, United Kingdom",
                    "line_items": [
                        {"sku": "BEV-COLA-330", "description": "Cola Classic 330ml", "quantity": 200},
                        {"sku": "BEV-LEMON-330", "description": "Lemonade 330ml", "quantity": 150},
                        {"sku": "BEV-ORANGE-500", "description": "Orange Juice 500ml", "quantity": 75},
                        {"sku": "SNK-CHIPS-150", "description": "Sea Salt Chips 150g", "quantity": 300},
                    ],
                }
            ],
            "notes": "Monthly restock order",
        },
        "email_002": {
            "customer_name": "Berlin Organic GmbH",
            "contact_name": "Markus Weber",
            "contact_email": "buying@berlinorganic.de",
            "po_number": None,
            "payment_terms": None,
            "is_new_customer": True,
            "vat_id": "DE123456789",
            "requested_delivery_date": None,
            "delivery_addresses": [
                {
                    "label": "Berlin Warehouse",
                    "address": "Industriestraße 45, 10317 Berlin, Germany",
                    "line_items": [
                        {"sku": "GT-ORG-100", "description": "Organic Green Tea 100g", "quantity": 50},
                        {"sku": "CT-ORG-50", "description": "Organic Chamomile Tea 50g", "quantity": 30},
                        {"sku": "PB-CHOC-60", "description": "Protein Bar Chocolate 60g", "quantity": 100},
                        {"sku": "PB-VAN-60", "description": "Protein Bar Vanilla 60g", "quantity": 25},
                    ],
                }
            ],
            "notes": "NEW CUSTOMER — first order, requests proforma invoice. VAT ID provided.",
        },
        "email_003": {
            "customer_name": "Supershop B.V.",
            "contact_name": "Pieter de Jong",
            "contact_email": "logistics@supershop.nl",
            "po_number": "SS-2026-MAR-BATCH",
            "payment_terms": "Net 60",
            "is_new_customer": False,
            "vat_id": None,
            "requested_delivery_date": None,
            "delivery_addresses": [
                {
                    "label": "Amsterdam store",
                    "address": "On file",
                    "line_items": [
                        {"sku": "BEV-COLA-330", "description": "Cola Classic 330ml", "quantity": 500},
                        {"sku": "BEV-LEMON-330", "description": "Lemonade 330ml", "quantity": 500},
                        {"sku": "BEV-ORANGE-500", "description": "Orange Juice 500ml", "quantity": 200},
                    ],
                },
                {
                    "label": "Rotterdam store",
                    "address": "On file",
                    "line_items": [
                        {"sku": "BEV-COLA-330", "description": "Cola Classic 330ml", "quantity": 300},
                        {"sku": "SNK-CHIPS-150", "description": "Sea Salt Chips 150g", "quantity": 400},
                        {"sku": "PB-CHOC-60", "description": "Protein Bar Chocolate 60g", "quantity": 200},
                    ],
                },
                {
                    "label": "Utrecht store",
                    "address": "On file",
                    "line_items": [
                        {"sku": "GT-ORG-100", "description": "Organic Green Tea 100g", "quantity": 100},
                        {"sku": "CT-ORG-50", "description": "Organic Chamomile Tea 50g", "quantity": 50},
                        {"sku": "PB-VAN-60", "description": "Protein Bar Vanilla 60g", "quantity": 150},
                    ],
                },
            ],
            "notes": "Multi-location batch order. Net 60 payment terms per contract.",
        },
    }
    return mock_results.get(email["id"])


# ---------------------------------------------------------------------------
# Business Logic
# ---------------------------------------------------------------------------

def match_customer(extracted: dict, customers: list) -> dict | None:
    """Match extracted order to existing customer in CRM."""
    email_domain = extracted["contact_email"].split("@")[-1].lower()
    for cust in customers:
        if cust["email_domain"].lower() == email_domain:
            return cust
    # Try fuzzy name match
    for cust in customers:
        if cust["name"].lower() in extracted["customer_name"].lower():
            return cust
    return None


def check_credit(customer: dict, order_total: float) -> dict:
    """Check if customer has sufficient credit for this order."""
    available_credit = customer["credit_limit"] - customer["outstanding_balance"]
    approved = order_total <= available_credit

    return {
        "credit_limit": customer["credit_limit"],
        "outstanding_balance": customer["outstanding_balance"],
        "available_credit": available_credit,
        "order_total": order_total,
        "approved": approved,
        "reason": None if approved else f"Order ${order_total:.2f} exceeds available credit ${available_credit:.2f}",
    }


def check_inventory(line_items: list, products: list) -> list:
    """Check stock availability for each line item."""
    product_map = {p["sku"]: p for p in products}
    results = []

    for item in line_items:
        sku = item["sku"]
        product = product_map.get(sku)

        if not product:
            results.append({
                "sku": sku,
                "description": item["description"],
                "requested": item["quantity"],
                "status": "SKU_NOT_FOUND",
                "available": 0,
                "shortfall": item["quantity"],
            })
            continue

        available = product["stock"]
        if item["quantity"] <= available:
            remaining_after = available - item["quantity"]
            low_stock_warning = remaining_after < product["low_stock_threshold"]
            results.append({
                "sku": sku,
                "description": product["name"],
                "requested": item["quantity"],
                "status": "LOW_STOCK_WARNING" if low_stock_warning else "IN_STOCK",
                "available": available,
                "shortfall": 0,
                "unit_price": product["unit_price"],
                "line_total": round(product["unit_price"] * item["quantity"], 2),
            })
        else:
            results.append({
                "sku": sku,
                "description": product["name"],
                "requested": item["quantity"],
                "status": "PARTIAL_STOCK",
                "available": available,
                "shortfall": item["quantity"] - available,
                "unit_price": product["unit_price"],
                "line_total": round(product["unit_price"] * available, 2),
            })

    return results


def calculate_order_total(inventory_results: list) -> float:
    """Calculate total order value from inventory check results."""
    return sum(r.get("line_total", 0) for r in inventory_results)


def build_erp_order(extracted: dict, customer: dict | None, credit_check: dict,
                    inventory_results: list, order_total: float) -> dict:
    """Build the final ERP-ready order object."""
    # Determine if exceptions need routing
    exceptions = []

    if extracted["is_new_customer"]:
        exceptions.append({
            "type": "NEW_CUSTOMER",
            "severity": "HIGH",
            "message": f"New customer: {extracted['customer_name']}. Manual review required before order processing.",
            "action": "Route to sales team for customer setup and credit approval",
        })

    if credit_check and not credit_check["approved"]:
        exceptions.append({
            "type": "CREDIT_EXCEEDED",
            "severity": "HIGH",
            "message": credit_check["reason"],
            "action": "Route to finance team for approval",
        })

    stock_issues = [r for r in inventory_results if r["status"] in ("PARTIAL_STOCK", "SKU_NOT_FOUND")]
    if stock_issues:
        for issue in stock_issues:
            exceptions.append({
                "type": "STOCK_ISSUE",
                "severity": "MEDIUM" if issue["status"] == "PARTIAL_STOCK" else "HIGH",
                "message": f"{issue['sku']}: requested {issue['requested']}, available {issue['available']}",
                "action": "Notify warehouse. Offer partial shipment or backorder.",
            })

    low_stock = [r for r in inventory_results if r["status"] == "LOW_STOCK_WARNING"]
    if low_stock:
        for item in low_stock:
            exceptions.append({
                "type": "LOW_STOCK_WARNING",
                "severity": "LOW",
                "message": f"{item['sku']}: stock will drop below threshold after this order",
                "action": "Trigger automated Purchase Order for replenishment",
            })

    requires_human = any(e["severity"] == "HIGH" for e in exceptions)

    return {
        "order_id": f"ORD-{datetime.now().strftime('%Y%m%d%H%M%S')}",
        "created_at": datetime.now().isoformat(),
        "status": "PENDING_REVIEW" if requires_human else "READY_FOR_FULFILLMENT",
        "source": "email_automation",
        "customer": {
            "id": customer["id"] if customer else "NEW",
            "name": extracted["customer_name"],
            "contact": extracted["contact_name"],
            "email": extracted["contact_email"],
            "is_new": extracted["is_new_customer"],
            "vat_id": extracted.get("vat_id"),
        },
        "po_number": extracted["po_number"],
        "payment_terms": extracted["payment_terms"] or (customer["payment_terms"] if customer else "Proforma"),
        "requested_delivery_date": extracted["requested_delivery_date"],
        "delivery_addresses": extracted["delivery_addresses"],
        "order_total": round(order_total, 2),
        "currency": customer["currency"] if customer else "EUR",
        "credit_check": credit_check,
        "inventory_check": inventory_results,
        "exceptions": exceptions,
        "requires_human_review": requires_human,
        "next_action": (
            "ROUTE_TO_HUMAN" if requires_human
            else "CREATE_WAREHOUSE_ORDER"
        ),
        "notes": extracted.get("notes", ""),
    }


# ---------------------------------------------------------------------------
# Main Pipeline
# ---------------------------------------------------------------------------

def process_email(email: dict, customers: list, products: list, use_mock: bool = False) -> dict:
    """Full pipeline: extract → match → credit → inventory → order."""
    print(f"\n{'='*70}")
    print(f"  Processing: {email['subject']}")
    print(f"  From: {email['from']}")
    print(f"{'='*70}")

    # Step 1: AI Extraction
    print("\n  [1/5] Extracting order data with AI...")
    if use_mock:
        extracted = mock_extract_order(email)
        print("        (using mock extraction — set ANTHROPIC_API_KEY for live AI)")
    else:
        extracted = extract_order_with_claude(email["body"], email["from"], email["subject"])
        if not extracted:
            extracted = mock_extract_order(email)
            print("        (fell back to mock extraction)")

    print(f"        Customer: {extracted['customer_name']}")
    print(f"        PO: {extracted['po_number'] or 'Not provided'}")
    print(f"        New customer: {'YES' if extracted['is_new_customer'] else 'No'}")
    total_items = sum(
        len(addr["line_items"]) for addr in extracted["delivery_addresses"]
    )
    total_qty = sum(
        item["quantity"]
        for addr in extracted["delivery_addresses"]
        for item in addr["line_items"]
    )
    print(f"        Line items: {total_items} products, {total_qty} total units")
    print(f"        Delivery locations: {len(extracted['delivery_addresses'])}")

    # Step 2: Customer Matching
    print("\n  [2/5] Matching customer in CRM...")
    customer = match_customer(extracted, customers)
    if customer:
        print(f"        MATCHED: {customer['name']} ({customer['id']})")
        print(f"        Credit limit: ${customer['credit_limit']:,.2f}")
        print(f"        Outstanding: ${customer['outstanding_balance']:,.2f}")
    elif extracted["is_new_customer"]:
        print(f"        NEW CUSTOMER: {extracted['customer_name']} — flagged for manual setup")
    else:
        print(f"        NOT FOUND: {extracted['customer_name']} — flagged for review")

    # Step 3: Inventory Check (aggregate across all delivery addresses)
    print("\n  [3/5] Checking inventory...")
    all_line_items = [
        item
        for addr in extracted["delivery_addresses"]
        for item in addr["line_items"]
    ]
    # Aggregate quantities by SKU for inventory check
    sku_totals = {}
    for item in all_line_items:
        sku = item["sku"]
        if sku in sku_totals:
            sku_totals[sku]["quantity"] += item["quantity"]
        else:
            sku_totals[sku] = {**item, "quantity": item["quantity"]}

    inventory_results = check_inventory(list(sku_totals.values()), products)
    order_total = calculate_order_total(inventory_results)

    for r in inventory_results:
        status_icon = {"IN_STOCK": "OK", "LOW_STOCK_WARNING": "!!", "PARTIAL_STOCK": "XX", "SKU_NOT_FOUND": "??"}
        icon = status_icon.get(r["status"], "  ")
        print(f"        [{icon}] {r['sku']}: {r['requested']} requested, {r['available']} available — {r['status']}")

    print(f"        Order total: ${order_total:,.2f}")

    # Step 4: Credit Check
    print("\n  [4/5] Running credit check...")
    credit_check = None
    if customer and not extracted["is_new_customer"]:
        credit_check = check_credit(customer, order_total)
        status = "APPROVED" if credit_check["approved"] else "DECLINED"
        print(f"        Available credit: ${credit_check['available_credit']:,.2f}")
        print(f"        Order total: ${credit_check['order_total']:,.2f}")
        print(f"        Status: {status}")
        if not credit_check["approved"]:
            print(f"        Reason: {credit_check['reason']}")
    else:
        print(f"        SKIPPED — {'new customer' if extracted['is_new_customer'] else 'customer not found'}")

    # Step 5: Build ERP Order
    print("\n  [5/5] Building ERP order...")
    erp_order = build_erp_order(extracted, customer, credit_check, inventory_results, order_total)

    print(f"        Order ID: {erp_order['order_id']}")
    print(f"        Status: {erp_order['status']}")
    print(f"        Next action: {erp_order['next_action']}")

    if erp_order["exceptions"]:
        print(f"\n        EXCEPTIONS ({len(erp_order['exceptions'])}):")
        for exc in erp_order["exceptions"]:
            print(f"          [{exc['severity']}] {exc['type']}: {exc['message']}")
            print(f"                Action: {exc['action']}")

    return erp_order


def main():
    parser = argparse.ArgumentParser(description="B2B Order Intake & Processing Demo")
    parser.add_argument("--email", default=str(SAMPLE_EMAILS), help="Path to emails JSON")
    parser.add_argument("--index", type=int, default=None, help="Process specific email index")
    parser.add_argument("--mock", action="store_true", help="Use mock AI extraction (no API key needed)")
    args = parser.parse_args()

    # Load data
    with open(args.email) as f:
        emails = json.load(f)
    customers = load_customers()
    products = load_inventory()

    print("\n" + "=" * 70)
    print("  B2B ORDER INTAKE & PROCESSING — AI-Powered Demo")
    print("  " + "=" * 66)
    print(f"  Emails to process: {len(emails) if args.index is None else 1}")
    print(f"  Customers in DB: {len(customers)}")
    print(f"  Products in catalog: {len(products)}")
    print(f"  Mode: {'Mock AI' if args.mock else 'Claude API'}")
    print("=" * 70)

    # Process emails
    if args.index is not None:
        emails_to_process = [emails[args.index]]
    else:
        emails_to_process = emails

    results = []
    for email in emails_to_process:
        order = process_email(email, customers, products, use_mock=args.mock)
        results.append(order)

    # Save results
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    output_file = OUTPUT_DIR / f"orders_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(output_file, "w") as f:
        json.dump(results, f, indent=2, default=str)

    # Summary
    print("\n" + "=" * 70)
    print("  PIPELINE SUMMARY")
    print("=" * 70)
    auto = [r for r in results if not r["requires_human_review"]]
    review = [r for r in results if r["requires_human_review"]]
    total_value = sum(r["order_total"] for r in results)

    print(f"  Total orders processed: {len(results)}")
    print(f"  Ready for fulfillment (auto): {len(auto)}")
    print(f"  Routed to human review: {len(review)}")
    print(f"  Total order value: ${total_value:,.2f}")
    print(f"  Results saved to: {output_file}")

    print("\n  ORDER BREAKDOWN:")
    for r in results:
        status_icon = "AUTO" if not r["requires_human_review"] else "REVIEW"
        exc_count = len(r["exceptions"])
        print(f"    [{status_icon}] {r['order_id']} | {r['customer']['name'][:30]} | ${r['order_total']:,.2f} | {exc_count} exceptions")

    print("\n" + "=" * 70)
    print("  In production, auto-approved orders would now trigger:")
    print("    → ERP order creation via REST API")
    print("    → Warehouse fulfillment workflow via n8n webhook")
    print("    → Confirmation email to customer")
    print("    → Inventory level update + low-stock PO trigger")
    print("=" * 70)

    return results


if __name__ == "__main__":
    main()
