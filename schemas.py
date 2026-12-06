from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class TicketExtraction(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    ticket_id: str = Field(pattern=r"^TKT-[0-9]{4}$")
    category: Literal["billing", "technical", "account", "other"]
    priority: Literal["low", "medium", "high"]
    summary: str = Field(min_length=10, max_length=300)
    requested_action: str | None = Field(min_length=3, max_length=300)
    missing_fields: list[
        Literal["category", "priority", "requested_action"]
    ]

    @model_validator(mode="after")
    def check_missing_field_policy(self):
        if len(self.missing_fields) != len(set(self.missing_fields)):
            raise ValueError("missing_fields must contain unique labels.")
        if "priority" in self.missing_fields and self.priority != "medium":
            raise ValueError("Unspecified priority must default to medium.")
        if "category" in self.missing_fields and self.category != "other":
            raise ValueError("Unspecified category must default to other.")
        return self

    @model_validator(mode="after")
    def check_missing_action(self):
        missing = "requested_action" in self.missing_fields
        if missing != (self.requested_action is None):
            raise ValueError(
                "A missing requested_action must be null and listed "
                "in missing_fields."
            )
        return self
