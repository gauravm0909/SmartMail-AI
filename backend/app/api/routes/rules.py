"""Automation rules CRUD and execution endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.automation_rule import AutomationRule
from app.models.user import User
from app.schemas.rules import (
    AutomationRuleCreate,
    AutomationRuleResponse,
    AutomationRuleUpdate,
    RuleExecutionDetail,
    RunRulesResponse,
)
from app.services.activity_service import record_activity
from app.services.rules_engine import evaluate_rules_for_user, seed_starter_rules

router = APIRouter(prefix="/rules", tags=["Automation Rules"])


def _get_user_rule(rule_id: int, user_id: int, db: Session) -> AutomationRule:
    rule = (
        db.query(AutomationRule)
        .filter(AutomationRule.id == rule_id, AutomationRule.user_id == user_id)
        .first()
    )
    if not rule:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Automation rule not found.")
    return rule


@router.get("", response_model=list[AutomationRuleResponse])
def list_rules(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[AutomationRuleResponse]:
    """List all automation rules configured by the user."""
    rules = (
        db.query(AutomationRule)
        .filter(AutomationRule.user_id == current_user.id)
        .order_by(AutomationRule.priority.asc(), AutomationRule.id.desc())
        .all()
    )
    return [AutomationRuleResponse.model_validate(r) for r in rules]


@router.post("", response_model=AutomationRuleResponse, status_code=status.HTTP_201_CREATED)
def create_rule(
    payload: AutomationRuleCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AutomationRuleResponse:
    """Create a new configurable email automation rule."""
    rule = AutomationRule(
        user_id=current_user.id,
        name=payload.name.strip(),
        description=payload.description.strip(),
        is_active=payload.is_active,
        condition_type=payload.condition_type,
        condition_value=payload.condition_value.strip(),
        action_type=payload.action_type,
        action_value=payload.action_value.strip(),
        priority=payload.priority,
    )
    db.add(rule)
    db.commit()
    db.refresh(rule)

    record_activity(
        db,
        user_id=current_user.id,
        event_type="settings_updated",
        entity_type="automation_rule",
        entity_id=rule.id,
        description=f"Created automation rule '{rule.name}'.",
    )
    return AutomationRuleResponse.model_validate(rule)


@router.patch("/{rule_id}", response_model=AutomationRuleResponse)
def update_rule(
    rule_id: int,
    payload: AutomationRuleUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AutomationRuleResponse:
    """Update or enable/disable an existing automation rule."""
    rule = _get_user_rule(rule_id, current_user.id, db)
    updates = payload.model_dump(exclude_unset=True)
    for key, val in updates.items():
        if isinstance(val, str):
            val = val.strip()
        setattr(rule, key, val)

    db.commit()
    db.refresh(rule)
    return AutomationRuleResponse.model_validate(rule)


@router.delete("/{rule_id}")
def delete_rule(
    rule_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Delete an automation rule."""
    rule = _get_user_rule(rule_id, current_user.id, db)
    db.delete(rule)
    db.commit()
    return {"deleted": True, "id": rule_id}


@router.post("/run", response_model=RunRulesResponse)
def run_rules_now(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RunRulesResponse:
    """Evaluate all active automation rules against synced emails and return audit details."""
    evaluated, triggered, details = evaluate_rules_for_user(current_user, db)
    return RunRulesResponse(
        evaluated_emails=evaluated,
        rules_triggered=triggered,
        details=[RuleExecutionDetail(**d) for d in details],
    )


@router.post("/seed-defaults", response_model=list[AutomationRuleResponse])
def create_starter_rules(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[AutomationRuleResponse]:
    """Create starter automation rules if the user does not have any yet."""
    rules = seed_starter_rules(current_user, db)
    return [AutomationRuleResponse.model_validate(r) for r in rules]
