from datetime import date
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LeaveRequest(StrictModel):
    leave_type: str = Field(min_length=1)
    start_date: date
    end_date: date
    reason: str | None = None
    employee_id: str | None = None

    @model_validator(mode="after")
    def check_dates(self):
        if self.end_date < self.start_date:
            raise ValueError("End date precedes start date")
        return self


class TicketRequest(StrictModel):
    title: str = Field(min_length=1)
    description: str = Field(min_length=1)
    category: Literal["HR", "IT"]
    priority: Literal["low", "medium", "high", "critical"] = "medium"


class LeaveUpdate(StrictModel):
    leave_id: UUID
    status: Literal["approved", "rejected"]


class TicketUpdate(StrictModel):
    ticket_id: UUID
    status: Literal["open", "in_progress", "resolved", "closed"]


WRITE_TOOLS = {
    "apply_leave": LeaveRequest,
    "create_ticket": TicketRequest,
    "update_leave_status": LeaveUpdate,
    "update_ticket_status": TicketUpdate,
}


class ProposedAction(StrictModel):
    action_id: str
    tool: str
    arguments: dict[str, str | None]
    duration_days: int | None = None


class PendingApproval(StrictModel):
    type: Literal["approval_required"] = "approval_required"
    approval_id: str
    actions: list[ProposedAction]


class ApprovalDecision(StrictModel):
    approval_id: str = Field(min_length=1)
    decision: Literal["approve", "reject", "edit"]
    action_id: str | None = None
    changes: dict[str, str | None] | None = None

    @model_validator(mode="after")
    def check_edit(self):
        if self.decision == "edit":
            if not self.action_id or not self.changes:
                raise ValueError("An edit requires action_id and changes")
        elif self.action_id is not None or self.changes is not None:
            raise ValueError("Only edits can change arguments")
        return self
