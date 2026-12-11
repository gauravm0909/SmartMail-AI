"""Database seed helpers for system email categories."""

from sqlalchemy.orm import Session

from app.models.email_category import EmailCategory

DEFAULT_CATEGORIES = [
    {
        "name": "Important",
        "color": "#F59E0B",
        "badge_bg": "bg-amber-500/15",
        "badge_text": "text-amber-600 dark:text-amber-400",
        "description": "High-value messages requiring attention or follow-up.",
    },
    {
        "name": "Work",
        "color": "#6366F1",
        "badge_bg": "bg-indigo-500/15",
        "badge_text": "text-indigo-600 dark:text-indigo-400",
        "description": "Workplace communications, projects, and meetings.",
    },
    {
        "name": "Personal",
        "color": "#10B981",
        "badge_bg": "bg-emerald-500/15",
        "badge_text": "text-emerald-600 dark:text-emerald-400",
        "description": "Personal correspondence from friends, family, or private contacts.",
    },
    {
        "name": "Promotions",
        "color": "#8B5CF6",
        "badge_bg": "bg-violet-500/15",
        "badge_text": "text-violet-600 dark:text-violet-400",
        "description": "Marketing campaigns, newsletters, product updates, and offers.",
    },
    {
        "name": "Spam",
        "color": "#64748B",
        "badge_bg": "bg-slate-500/15",
        "badge_text": "text-slate-600 dark:text-slate-400",
        "description": "Unsolicited, suspicious, or junk messages.",
    },
    {
        "name": "Urgent",
        "color": "#EF4444",
        "badge_bg": "bg-rose-500/15",
        "badge_text": "text-rose-600 dark:text-rose-400",
        "description": "Time-sensitive alerts, strict deadlines, or critical incidents.",
    },
    {
        "name": "General",
        "color": "#0EA5E9",
        "badge_bg": "bg-sky-500/15",
        "badge_text": "text-sky-600 dark:text-sky-400",
        "description": "Routine notifications, receipts, and uncategorized mail.",
    },
]


def seed_default_categories(db: Session) -> list[EmailCategory]:
    """Ensure the 7 standard email categories exist idempotently."""
    existing = {cat.name: cat for cat in db.query(EmailCategory).all()}
    created = False
    for spec in DEFAULT_CATEGORIES:
        if spec["name"] not in existing:
            db.add(EmailCategory(**spec, is_system=True))
            created = True
    if created:
        db.commit()
    return db.query(EmailCategory).order_by(EmailCategory.id.asc()).all()
