"""
Pydantic v2 request and response models for QueueStorm Investigator.

Source of truth: SPEC.md (extracted from SUST_Hackathon_Preli_Problem_Statement.pdf).

Enum values are COPIED VERBATIM from SPEC.md. Variants (case
differences, plural forms, alternate spellings) will be scored as
schema violations per the spec, so never paraphrase these.
"""

from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

# ---------------------------------------------------------------------------
# Request enums (Section 5.1)
# ---------------------------------------------------------------------------

Language = Literal["en", "bn", "mixed"]
Channel = Literal["in_app_chat", "call_center", "email", "merchant_portal", "field_agent"]
UserType = Literal["customer", "merchant", "agent", "unknown"]

# ---------------------------------------------------------------------------
# Transaction history entry enums (Section 5.2)
# ---------------------------------------------------------------------------

TransactionType = Literal["transfer", "payment", "cash_in", "cash_out", "settlement", "refund"]
TransactionStatus = Literal["completed", "failed", "pending", "reversed"]

# ---------------------------------------------------------------------------
# Response enums (Sections 6.1, 7.1, 7.2)
# ---------------------------------------------------------------------------

EvidenceVerdict = Literal["consistent", "inconsistent", "insufficient_data"]
CaseType = Literal[
    "wrong_transfer",
    "payment_failed",
    "refund_request",
    "duplicate_payment",
    "merchant_settlement_delay",
    "agent_cash_in_issue",
    "phishing_or_social_engineering",
    "other",
]
Severity = Literal["low", "medium", "high", "critical"]
Department = Literal[
    "customer_support",
    "dispute_resolution",
    "payments_ops",
    "merchant_operations",
    "agent_operations",
    "fraud_risk",
]


# ---------------------------------------------------------------------------
# Request models
# ---------------------------------------------------------------------------

class TransactionHistoryEntry(BaseModel):
    """One entry inside the request's transaction_history array (Section 5.2)."""

    transaction_id: str
    timestamp: str = Field(description="ISO 8601 timestamp string")
    type: TransactionType
    amount: float = Field(description="Amount in BDT")
    counterparty: str = Field(description="Recipient phone, merchant ID, or agent ID")
    status: TransactionStatus


class AnalyzeTicketRequest(BaseModel):
    """POST /analyze-ticket request body (Section 5).

    extra='ignore' so a judge harness that sends harmless metadata
    fields does not fail the whole request. str_strip_whitespace
    handles padded real-world input gracefully.
    """

    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    ticket_id: str = Field(description="Unique ticket identifier. Must be echoed in the response.")
    complaint: str = Field(description="Customer complaint text in English, Bangla, or mixed Banglish.")
    language: Optional[Language] = None
    channel: Optional[Channel] = None
    user_type: Optional[UserType] = None
    campaign_context: Optional[str] = Field(default=None, description="Campaign identifier provided by the harness.")
    transaction_history: Optional[list[TransactionHistoryEntry]] = Field(
        default=None,
        description="List of recent transactions (typically 2 to 5 entries). May be empty for safety only cases.",
    )
    metadata: Optional[dict] = Field(default=None, description="Additional simulated context provided by the harness.")


# ---------------------------------------------------------------------------
# Response models
# ---------------------------------------------------------------------------

class AnalyzeTicketResponse(BaseModel):
    """POST /analyze-ticket response body (Section 6.1)."""

    ticket_id: str = Field(description="Must match the value sent in the request.")
    relevant_transaction_id: Optional[str] = Field(
        default=None,
        description="Transaction ID the complaint refers to, or null if none in the provided history matches.",
    )
    evidence_verdict: EvidenceVerdict
    case_type: CaseType
    severity: Severity
    department: Department
    agent_summary: str = Field(description="Concise agent ready summary of the case (one to two sentences).")
    recommended_next_action: str = Field(description="Suggested operational next step for the support agent.")
    customer_reply: str = Field(description="Safe official reply that respects all safety rules in Section 8.")
    human_review_required: bool = Field(
        description="True for disputes, suspicious cases, high value cases, or ambiguous evidence.",
    )
    confidence: Optional[float] = Field(default=None, ge=0.0, le=1.0, description="Float between 0 and 1.")
    reason_codes: Optional[list[str]] = Field(
        default=None,
        description="Short reason labels supporting the decision.",
    )