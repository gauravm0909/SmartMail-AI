"""Transparent email automation rules evaluation engine."""

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session, joinedload

from app.models.ai_draft import AIGeneratedDraft
from app.models.automation_rule import AutomationRule
from app.models.email_category import EmailCategory
from app.models.email_metadata import EmailMetadata
from app.models.user import User
from app.services.activity_service import record_activity
from app.services.ai_service import generate_reply_draft


def _rule_matches(rule: AutomationRule, email: EmailMetadata) -> bool:
    """Evaluate a rule condition deterministically against an email record."""
    target = rule.condition_value.strip().lower()
    if not target:
        return False

    if rule.condition_type == "sender_contains":
        return target in email.sender_email.lower() or target in email.sender_name.lower()
    if rule.condition_type == "subject_contains":
        return target in email.subject.lower()
    if rule.condition_type == "category_equals":
        return email.category is not None and email.category.name.lower() == target
    if rule.condition_type == "keyword_match":
        return target in email.subject.lower() or target in email.snippet.lower()
    return False


def _apply_rule_action(
    rule: AutomationRule, email: EmailMetadata, user: User, db: Session
) -> bool:
    """Execute a transparent non-destructive rule action; return True if state changed."""
    action = rule.action_type
    value = rule.action_value.strip()

    if action == "apply_label":
        label = value.upper()
        current_labels = list(email.labels or [])
        if label in current_labels:
            return False
        email.labels = current_labels + [label]
        return True

    if action == "assign_category":
        cat = db.query(EmailCategory).filter(EmailCategory.name.ilike(value)).first()
        if not cat or email.category_id == cat.id:
            return False
        email.category_id = cat.id
        email.classification_reason = f"Automation Rule: {rule.name}"
        return True

    if action == "flag_urgent":
        urgent_cat = db.query(EmailCategory).filter(EmailCategory.name == "Urgent").first()
        changed = False
        if urgent_cat and email.category_id != urgent_cat.id:
            email.category_id = urgent_cat.id
            email.classification_reason = f"Flagged urgent by rule: {rule.name}"
            changed = True
        if not email.is_starred:
            email.is_starred = True
            changed = True
        current_labels = list(email.labels or [])
        if "URGENT" not in current_labels:
            email.labels = current_labels + ["URGENT"]
            changed = True
        return changed

    if action == "generate_draft_reply":
        tone = value.lower() if value.lower() in ("professional", "friendly", "formal") else "professional"
        existing_draft = (
            db.query(AIGeneratedDraft)
            .filter(
                AIGeneratedDraft.user_id == user.id,
                AIGeneratedDraft.email_id == email.id,
                AIGeneratedDraft.status.in_(["draft", "edited", "sent"]),
            )
            .first()
        )
        if existing_draft:
            return False
        generate_reply_draft(
            email_record=email,
            tone=tone,
            instructions=f"Drafted automatically by rule '{rule.name}'. Requires user review before sending.",
            user=user,
            db=db,
        )
        return True

    return False


def evaluate_rules_for_user(
    user: User, db: Session, emails: Optional[list[EmailMetadata]] = None
) -> tuple[int, int, list[dict]]:
    """Run all active rules in priority order against the user's emails."""
    rules = (
        db.query(AutomationRule)
        .filter(AutomationRule.user_id == user.id, AutomationRule.is_active.is_(True))
        .order_by(AutomationRule.priority.asc(), AutomationRule.id.asc())
        .all()
    )
    if not rules:
        return 0, 0, []

    target_emails = emails or (
        db.query(EmailMetadata)
        .options(joinedload(EmailMetadata.category))
        .filter(EmailMetadata.user_id == user.id)
        .order_by(EmailMetadata.received_at.desc())
        .all()
    )

    execution_details: list[dict] = []
    now = datetime.now(timezone.utc)

    for email in target_emails:
        for rule in rules:
            if not _rule_matches(rule, email):
                continue
            applied = _apply_rule_action(rule, email, user, db)
            if applied:
                rule.executions_count += 1
                rule.last_executed_at = now
                record_activity(
                    db,
                    user_id=user.id,
                    event_type="rule_triggered",
                    entity_type="automation_rule",
                    entity_id=rule.id,
                    description=(
                        f"Rule '{rule.name}' applied '{rule.action_type}: {rule.action_value}' "
                        f"to '{email.subject[:50]}'."
                    ),
                    metadata={
                        "rule_id": rule.id,
                        "email_id": email.id,
                        "action_type": rule.action_type,
                        "action_value": rule.action_value,
                    },
                    commit=False,
                )
                execution_details.append(
                    {
                        "rule_id": rule.id,
                        "rule_name": rule.name,
                        "email_id": email.id,
                        "email_subject": email.subject,
                        "action_type": rule.action_type,
                        "action_value": rule.action_value,
                    }
                )

    if execution_details:
        db.commit()

    return len(target_emails), len(execution_details), execution_details


def seed_starter_rules(user: User, db: Session) -> list[AutomationRule]:
    """Create starter automation rules idempotently if user has none."""
    existing = db.query(AutomationRule).filter(AutomationRule.user_id == user.id).all()
    if existing:
        return existing

    starters = [
        AutomationRule(
            user_id=user.id,
            name="Flag Latency & Incident Alerts",
            description="Automatically flag production incident or latency emails as Urgent.",
            condition_type="keyword_match",
            condition_value="latency",
            action_type="flag_urgent",
            action_value="URGENT",
            priority=1,
            is_active=True,
        ),
        AutomationRule(
            user_id=user.id,
            name="Categorize Newsletters",
            description="Assign Promotions category to newsletter senders.",
            condition_type="sender_contains",
            condition_value="newsletter@",
            action_type="assign_category",
            action_value="Promotions",
            priority=5,
            is_active=True,
        ),
        AutomationRule(
            user_id=user.id,
            name="VIP Label for Engineering Leadership",
            description="Apply VIP label to emails from acmecloud.io leadership.",
            condition_type="sender_contains",
            condition_value="acmecloud.io",
            action_type="apply_label",
            action_value="VIP",
            priority=8,
            is_active=True,
        ),
        AutomationRule(
            user_id=user.id,
            name="Prepare Draft for Important Emails",
            description="Generate an editable professional reply draft for Important emails.",
            condition_type="category_equals",
            condition_value="Important",
            action_type="generate_draft_reply",
            action_value="professional",
            priority=12,
            is_active=True,
        ),
    ]
    db.add_all(starters)
    db.commit()
    for rule in starters:
        db.refresh(rule)
    return starters
