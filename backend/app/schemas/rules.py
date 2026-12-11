"""Pydantic schemas for configurable email automation rules."""

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

ConditionType = Literal[
    "sender_contains",
    "subject_contains",
    "category_equals",
    "keyword_match",
]

ActionType = Literal[
    "apply_label",
    "assign_category",
    "flag_urgent",
    "generate_draft_reply",
]


class AutomationRuleCreate(BaseModel):
    """Payload to create a new automation rule."""

    name: str = Field(min_length=2, max_length=150)
    description: str = Field(default="", max_length=500)
    is_active: bool = True
    condition_type: ConditionType
    condition_value: str = Field(min_length=1, max_length=255)
    action_type: ActionType
    action_value: str = Field(min_length=1, max_length=255)
    priority: int = Field(default=10, ge=1, le=100)


class AutomationRuleUpdate(BaseModel):
    """Payload to update or toggle an existing automation rule."""

    name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    description: Optional[str] = Field(default=None, max_length=500)
    is_active: Optional[bool] = None
    condition_type: Optional[ConditionType] = None
    condition_value: Optional[str] = Field(default=None, min_length=1, max_length=255)
    action_type: Optional[ActionType] = None
    action_value: Optional[str] = Field(default=None, min_length=1, max_length=255)
    priority: Optional[int] = Field(default=None, ge=1, le=100)


class AutomationRuleResponse(BaseModel):
    """Serialized automation rule."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str
    is_active: bool
    condition_type: str
    condition_value: str
    action_type: str
    action_value: str
    priority: int
    executions_count: int
    last_executed_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


class RuleExecutionDetail(BaseModel):
    """Details of a single rule match applied to an email."""

    rule_id: int
    rule_name: str
    email_id: int
    email_subject: str
    action_type: str
    action_value: str


class RunRulesResponse(BaseModel):
    """Summary returned after evaluating active automation rules."""

    evaluated_emails: int
    rules_triggered: int
    details: list[RuleExecutionDetail]
