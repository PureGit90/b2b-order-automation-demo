# B2B Order Intake — Automation Workflow

```mermaid
graph TD
    A[Email Inbox<br/>IMAP / Webhook] -->|New email detected| B[AI Order Extraction<br/>Claude API]
    B -->|Structured JSON| C{Customer<br/>Match?}

    C -->|Existing customer| D[Credit Check<br/>Query ERP API]
    C -->|New customer| E[Flag for<br/>Manual Review]
    C -->|Not found| E

    D -->|Credit OK| F[Inventory Check<br/>Query WMS API]
    D -->|Credit exceeded| G[Route to<br/>Finance Team]

    E --> F

    F --> H{All items<br/>in stock?}

    H -->|Yes| I[Create ERP Order<br/>REST API]
    H -->|Partial stock| J[Exception Handler<br/>Partial shipment / Backorder]
    H -->|Out of stock| K[Route to<br/>Warehouse Team]

    J --> I
    G --> L[Human Review Queue]
    K --> L

    I --> M[Trigger Warehouse<br/>Fulfillment via n8n]
    I --> N[Send Confirmation<br/>Email to Customer]
    I --> O[Update Inventory<br/>+ Low Stock PO Trigger]

    L --> P[Manual Decision<br/>Approve / Modify / Reject]
    P -->|Approved| I
    P -->|Rejected| Q[Notify Customer]

    style A fill:#e1f5fe
    style B fill:#fff3e0
    style I fill:#e8f5e9
    style L fill:#fce4ec
    style M fill:#e8f5e9
    style N fill:#e8f5e9
    style O fill:#e8f5e9
```

## 5-Layer Architecture

| Layer | Component | Details |
|-------|-----------|---------|
| **Trigger** | Email inbox monitor | IMAP polling or n8n webhook on new email |
| **Input** | Unstructured email + PDF attachments | B2B orders in any format (free text, tables, PDFs) |
| **Processing** | Claude API extraction → CRM match → Credit check → Inventory check | AI parses orders, business rules validate |
| **Output** | ERP order creation + warehouse fulfillment + customer notification | Via REST API, n8n workflow, SMTP |
| **Verification** | Exception routing + audit log + dashboard | Human review for edge cases, full audit trail |

## n8n Workflow Integration Points

```
n8n Webhook (trigger)
  → Run Python order parser
  → IF auto-approved:
      → POST to ERP API (create order)
      → POST to WMS API (create pick list)
      → SMTP send confirmation email
      → IF low stock: POST to ERP (create PO)
  → IF needs review:
      → POST to Slack (exception alert)
      → Create Notion task for review
```
