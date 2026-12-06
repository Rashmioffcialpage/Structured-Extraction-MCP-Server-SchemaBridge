from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from schemas import TicketExtraction


class ReviewDecision(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    review_id: int = Field(gt=0)
    decision: Literal["approve", "reject"]
    reviewer: str = Field(min_length=1, max_length=100)
    reason: str = Field(min_length=5, max_length=500)
    corrected_ticket: TicketExtraction | None = None

    @model_validator(mode="after")
    def validate_decision(self):
        if not self.reviewer.strip():
            raise ValueError("Reviewer must not be blank.")
        if len(self.reason.strip()) < 5:
            raise ValueError("A meaningful review reason is required.")

        if self.decision == "approve":
            if self.corrected_ticket is None:
                raise ValueError("Approval requires a corrected ticket.")
            if self.corrected_ticket.missing_fields:
                raise ValueError("Approval requires all missing fields resolved.")
        elif self.corrected_ticket is not None:
            raise ValueError("Rejection must not include a corrected ticket.")

        return self
