"""Analytics aggregation service for dashboard KPIs and interactive charts."""

from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session, joinedload

from app.models.activity_log import ActivityLog
from app.models.ai_draft import AIGeneratedDraft
from app.models.automation_rule import AutomationRule
from app.models.email_category import EmailCategory
from app.models.email_metadata import EmailMetadata
from app.models.user import User


def build_analytics_overview(user: User, db: Session) -> dict:
    """Compute real-time inbox, AI draft, automation, and 7-day trend metrics."""
    emails = (
        db.query(EmailMetadata)
        .options(joinedload(EmailMetadata.category))
        .filter(EmailMetadata.user_id == user.id)
        .all()
    )
    categories = db.query(EmailCategory).order_by(EmailCategory.id.asc()).all()
    drafts = db.query(AIGeneratedDraft).filter(AIGeneratedDraft.user_id == user.id).all()
    active_rules_count = (
        db.query(AutomationRule)
        .filter(AutomationRule.user_id == user.id, AutomationRule.is_active.is_(True))
        .count()
    )
    recent_logs = (
        db.query(ActivityLog)
        .filter(ActivityLog.user_id == user.id)
        .order_by(ActivityLog.created_at.desc())
        .limit(12)
        .all()
    )

    total_emails = len(emails)
    unread_emails = sum(1 for e in emails if not e.is_read)
    categorized_emails = sum(1 for e in emails if e.category_id is not None)
    important_emails = sum(
        1 for e in emails if e.category is not None and e.category.name in ("Important", "Urgent")
    )

    ai_drafts_count = sum(1 for d in drafts if d.status != "discarded")
    sent_drafts_count = sum(1 for d in drafts if d.status == "sent")

    counts_by_cat: dict[str, int] = {cat.name: 0 for cat in categories}
    for e in emails:
        if e.category and e.category.name in counts_by_cat:
            counts_by_cat[e.category.name] += 1

    category_breakdown = [
        {"category": cat.name, "count": counts_by_cat[cat.name], "color": cat.color}
        for cat in categories
    ]

    # Build trailing 7-day activity buckets in UTC
    today = datetime.now(timezone.utc).date()
    day_buckets: dict[str, dict] = {}
    for offset in range(6, -1, -1):
        d = today - timedelta(days=offset)
        iso = d.isoformat()
        day_buckets[iso] = {
            "date": iso,
            "label": d.strftime("%a"),
            "received": 0,
            "categorized": 0,
            "drafts": 0,
        }

    for e in emails:
        rec_dt = e.received_at
        if rec_dt.tzinfo is None:
            rec_dt = rec_dt.replace(tzinfo=timezone.utc)
        iso = rec_dt.astimezone(timezone.utc).date().isoformat()
        if iso in day_buckets:
            day_buckets[iso]["received"] += 1
            if e.category_id is not None:
                day_buckets[iso]["categorized"] += 1

    for d_item in drafts:
        if d_item.status == "discarded":
            continue
        cr_dt = d_item.created_at
        if cr_dt.tzinfo is None:
            cr_dt = cr_dt.replace(tzinfo=timezone.utc)
        iso = cr_dt.astimezone(timezone.utc).date().isoformat()
        if iso in day_buckets:
            day_buckets[iso]["drafts"] += 1

    return {
        "total_emails": total_emails,
        "important_emails": important_emails,
        "unread_emails": unread_emails,
        "categorized_emails": categorized_emails,
        "ai_drafts_count": ai_drafts_count,
        "sent_drafts_count": sent_drafts_count,
        "active_rules_count": active_rules_count,
        "category_breakdown": category_breakdown,
        "weekly_activity": list(day_buckets.values()),
        "recent_activity": recent_logs,
    }
