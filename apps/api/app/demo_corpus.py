"""Synthetic, non-sensitive documents for repeatable industry demonstrations."""

from dataclasses import dataclass
from typing import cast

import fitz


@dataclass(frozen=True)
class DemoDocument:
    industry: str
    filename: str
    title: str
    audience: str
    body: tuple[str, ...]


DEMO_DOCUMENTS = (
    DemoDocument(
        industry="finance",
        filename="finance_expense_and_reimbursement_policy.pdf",
        title="Northstar Community Bank — Expense and Reimbursement Policy",
        audience="finance-operations",
        body=(
            "SYNTHETIC TRAINING DOCUMENT — NOT A REAL BANK POLICY",
            "Policy owner: Finance Operations | Version: 1.0 | Effective: 2026-01-01",
            "Employees must submit itemized expense claims within 30 calendar "
            "days. Each claim must identify the business purpose, cost centre, "
            "transaction date, currency, and approving manager.",
            "A line manager may approve ordinary business expenses up to the "
            "internal threshold assigned to that role. Claims above that "
            "threshold require Finance Operations review. Employees may not "
            "approve their own expenses.",
            "Receipts must be retained in the institution's approved records "
            "system. Missing receipts require a written explanation and "
            "secondary approval. This demonstration policy does not define "
            "real accounting or regulatory obligations.",
            "Questions about exceptions must be referred to Finance "
            "Operations. The assistant must summarize this policy only and "
            "must not approve, deny, or execute a payment.",
        ),
    ),
    DemoDocument(
        industry="finance",
        filename="finance_compliance_escalation_procedure.pdf",
        title="Northstar Community Bank — Compliance Escalation Procedure",
        audience="compliance-team",
        body=(
            "SYNTHETIC TRAINING DOCUMENT — NOT A REAL COMPLIANCE PROCEDURE",
            "Policy owner: Compliance Office | Version: 1.0 | Effective: 2026-01-01",
            "Staff who identify a potential policy breach must preserve "
            "relevant records and notify the designated Compliance Officer "
            "through the approved internal channel.",
            "The initial report should contain the date observed, business "
            "unit, relevant policy reference, and a factual description. Staff "
            "should avoid speculation and must not investigate beyond their "
            "assigned responsibilities.",
            "The Compliance Officer records the report, assigns an internal "
            "reference, and determines the appropriate review path. Access to "
            "case details is limited to staff with an approved business need.",
            "This document is a fictional workflow example. The assistant may "
            "locate and summarize the steps but must not classify a person as "
            "suspicious or make a regulatory filing decision.",
        ),
    ),
    DemoDocument(
        industry="healthcare",
        filename="healthcare_procurement_approval_policy.pdf",
        title="Harborview Teaching Clinic — Procurement Approval Policy",
        audience="procurement-team",
        body=(
            "SYNTHETIC TRAINING DOCUMENT — NOT A REAL CLINICAL OR HOSPITAL POLICY",
            "Policy owner: Administration and Procurement | Version: 1.0 | "
            "Effective: 2026-01-01",
            "All purchase requests must state the requesting department, item "
            "description, quantity, operational purpose, estimated cost, and "
            "proposed supplier.",
            "The department manager reviews the operational need. Procurement "
            "checks supplier documentation and obtains the required quotations "
            "under the institution's internal purchasing rules.",
            "A purchase order may be issued only after the required approvals "
            "are recorded. Requesters must not split purchases to avoid an "
            "approval threshold. Emergency requests require a written "
            "rationale and retrospective administrative review.",
            "This fictional policy supports administrative information "
            "retrieval only. It does not recommend medicines, devices, "
            "treatments, or clinical care.",
        ),
    ),
    DemoDocument(
        industry="healthcare",
        filename="healthcare_information_incident_response.pdf",
        title="Harborview Teaching Clinic — Information Incident Response Guide",
        audience="privacy-office",
        body=(
            "SYNTHETIC TRAINING DOCUMENT — NOT A REAL PRIVACY OR LEGAL STANDARD",
            "Policy owner: Privacy Office | Version: 1.0 | Effective: 2026-01-01",
            "A staff member who suspects that institutional information has "
            "been lost, misdirected, or accessed without authorization must "
            "promptly notify the Privacy Office using the approved incident "
            "channel.",
            "The report should include the time discovered, system or record "
            "category involved, a concise factual description, and immediate "
            "containment steps already taken. Do not include passwords or "
            "unnecessary personal details in the report.",
            "The Privacy Office coordinates triage, evidence preservation, "
            "access review, and escalation to the institution's designated "
            "leadership. Staff must not delete evidence or contact affected "
            "individuals unless instructed by the authorized response lead.",
            "This guide is fictional and is not legal advice. The assistant "
            "can retrieve the reporting steps but cannot determine legal "
            "notification duties or make clinical decisions.",
        ),
    ),
)


def build_pdf(document: DemoDocument) -> bytes:
    """Create a small text PDF with stable content and no external resources."""
    pdf = fitz.open()
    page = pdf.new_page(width=612, height=792)
    page.insert_textbox(
        fitz.Rect(54, 72, 558, 160),
        document.title.replace("—", "-").replace("–", "-"),
        fontsize=17,
        fontname="helv",
    )
    page.insert_textbox(
        fitz.Rect(54, 180, 558, 740),
        "\n\n".join(
            paragraph.replace("—", "-").replace("–", "-")
            for paragraph in document.body
        ),
        fontsize=10,
        fontname="helv",
        lineheight=1.35,
    )
    pdf.set_metadata(
        {"title": document.title, "author": "NYA Intelligence Synthetic Demo"}
    )
    result = pdf.tobytes(garbage=4, deflate=True)
    pdf.close()
    return cast(bytes, result)
