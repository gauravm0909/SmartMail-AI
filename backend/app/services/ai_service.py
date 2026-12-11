"""AI Service Orchestrator supporting Google Gemini, Anthropic Claude, and Safe Mock Mode."""

import json
import re
from datetime import datetime, timezone
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.ai_draft import AIGeneratedDraft
from app.models.email_category import EmailCategory
from app.models.email_metadata import EmailMetadata
from app.models.user import User
from app.services.activity_service import record_activity
from app.services.gmail_service import (
    fetch_full_email_content,
    get_active_gmail_account,
    send_gmail_reply,
)

VALID_CATEGORIES = ("Important", "Work", "Personal", "Promotions", "Spam", "Urgent", "General")


def resolve_ai_provider(preferred: Optional[str]) -> str:
    """Resolve an active AI provider, falling back to safe mock mode when keys are absent."""
    settings = get_settings()
    choice = (preferred or settings.DEFAULT_AI_PROVIDER or "gemini").lower().strip()

    if choice == "gemini" and settings.has_gemini_key:
        return "gemini"
    if choice == "claude" and settings.has_anthropic_key:
        return "claude"
    if choice == "mock":
        return "mock"

    # Cross-fallback if the other real provider key is configured
    if settings.has_gemini_key:
        return "gemini"
    if settings.has_anthropic_key:
        return "claude"

    if settings.ENABLE_DEMO_MODE:
        return "mock"

    raise HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="No AI provider API key is configured and demo mode is disabled.",
    )


def _extract_json_object(raw_text: str) -> dict:
    """Parse JSON from LLM output, stripping optional markdown code fences."""
    cleaned = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*\})\s*```", cleaned, flags=re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1)
    else:
        brace_match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
        if brace_match:
            cleaned = brace_match.group(0)
    return json.loads(cleaned)


def _call_llm(provider: str, system_prompt: str, user_prompt: str) -> str:
    """Invoke Gemini or Claude SDK cleanly via a unified interface."""
    settings = get_settings()

    if provider == "gemini":
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=settings.GEMINI_API_KEY)
        response = client.models.generate_content(
            model=settings.GEMINI_MODEL,
            contents=user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                temperature=0.2,
            ),
        )
        return response.text or ""

    if provider == "claude":
        import anthropic

        client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)
        message = client.messages.create(
            model=settings.ANTHROPIC_MODEL,
            max_tokens=1024,
            temperature=0.2,
            system=system_prompt,
            messages=[{"role": "user", "content": user_prompt}],
        )
        text_blocks = [blk.text for blk in message.content if hasattr(blk, "text")]
        return "\n".join(text_blocks)

    raise ValueError(f"Unsupported LLM provider: {provider}")


def _heuristic_classify(subject: str, sender: str, snippet: str) -> tuple[str, float, str]:
    """Deterministic classification used in safe local mock mode."""
    text = f"{subject} {sender} {snippet}".lower()

    if any(k in text for k in ("crypto bonus", "winner", "bank details", "prize-alert", "claim your $")):
        return "Spam", 0.97, "Detected suspicious prize/phishing keywords."
    if any(k in text for k in ("urgent", "sev-2", "latency spike", "incident", "immediately", "today 4:00 pm")):
        return "Urgent", 0.95, "Contains time-critical incident or immediate deadline indicators."
    if any(k in text for k in ("50% off", "newsletter", "sale", "bootcamp", "promo", "winter50", "digest")):
        return "Promotions", 0.92, "Matches marketing newsletter or promotional offer patterns."
    if any(k in text for k in ("interview", "grant renewal", "sign-off", "contract", "deadline")):
        return "Important", 0.91, "High-priority action, contract, or interview communication."
    if any(k in text for k in ("roadmap", "sprint", "linear", "dependabot", "github", "pull request", "architecture")):
        return "Work", 0.90, "Engineering, project management, or workplace collaboration."
    if any(k in text for k in ("hiking", "dinner", "brunch", "weekend", "carpool", "@gmail.com")):
        return "Personal", 0.88, "Personal correspondence from an individual contact."
    return "General", 0.84, "Standard notification or receipt requiring no urgent action."


def _heuristic_summarize(subject: str, sender_name: str, body_text: str) -> dict:
    """Extract structured summary, action items, deadlines, and dates without an external API key."""
    lines = [line.strip() for line in body_text.splitlines() if line.strip()]
    sentences = [
        s.strip()
        for s in re.split(r"(?<=[.!?])\s+", " ".join(lines))
        if len(s.strip()) > 15
    ]

    summary = " ".join(sentences[:2]) if sentences else f"Email from {sender_name} regarding {subject}."
    key_points = [line.lstrip("-*0123456789. ") for line in lines if len(line) > 20][:4]

    action_items: list[str] = []
    for line in lines:
        lower = line.lower()
        if any(
            verb in lower
            for verb in (
                "please ",
                "audit ",
                "submit ",
                "review ",
                "sign ",
                "confirm ",
                "let me know",
                "upload ",
                "action item",
                "merge ",
            )
        ):
            cleaned = re.sub(r"^(action items?:|\d+\.|-|\*)\s*", "", line, flags=re.IGNORECASE).strip()
            if cleaned and cleaned not in action_items:
                action_items.append(cleaned)

    if not action_items:
        action_items = ["Review message details and decide whether a follow-up is needed."]

    date_matches = re.findall(
        r"\b(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday|Today|Tomorrow|"
        r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{1,2})\b",
        body_text,
        flags=re.IGNORECASE,
    )
    time_matches = re.findall(r"\b\d{1,2}:\d{2}\s*(?:AM|PM|UTC|IST)?\b", body_text, flags=re.IGNORECASE)

    important_dates = list(dict.fromkeys([d.strip() for d in date_matches + time_matches]))[:5]
    deadlines = [
        line
        for line in lines
        if any(kw in line.lower() for kw in ("by ", "before ", "due", "deadline", "ends "))
    ][:3]

    return {
        "summary": summary[:450],
        "key_points": key_points or [summary[:200]],
        "action_items": action_items[:4],
        "deadlines": deadlines,
        "important_dates": important_dates,
    }


def _heuristic_reply(
    sender_name: str, subject: str, body_text: str, tone: str, instructions: Optional[str]
) -> tuple[str, str]:
    """Generate a tailored editable reply draft in the requested tone."""
    first_name = sender_name.split()[0] if sender_name else "there"
    reply_subject = subject if subject.lower().startswith("re:") else f"Re: {subject}"
    custom_note = f"\n\nAdditionally, {instructions.strip()}" if instructions and instructions.strip() else ""

    summary_data = _heuristic_summarize(subject, sender_name, body_text)
    focus_item = summary_data["action_items"][0] if summary_data["action_items"] else "the points raised"

    if tone == "friendly":
        body = (
            f"Hi {first_name},\n\n"
            f"Thanks so much for reaching out about \"{subject}\"!\n\n"
            f"I've noted the details—especially around: {focus_item} "
            f"I'll take a closer look and circle back with an update shortly.{custom_note}\n\n"
            f"Best,\nSmartMail User"
        )
    elif tone == "formal":
        body = (
            f"Dear {sender_name or 'Sir/Madam'},\n\n"
            f"Thank you for your correspondence regarding \"{subject}\".\n\n"
            f"Please be advised that I have received your message and am currently addressing the following item: "
            f"{focus_item} I will provide a formal update as soon as the review is complete.{custom_note}\n\n"
            f"Sincerely,\nSmartMail User"
        )
    else:  # professional
        body = (
            f"Hi {first_name},\n\n"
            f"Thank you for the update regarding \"{subject}\".\n\n"
            f"I have reviewed your message and prioritized the next step ({focus_item}). "
            f"I will follow up with confirmation once completed.{custom_note}\n\n"
            f"Best regards,\nSmartMail User"
        )

    return reply_subject, body


def classify_email_record(
    email_record: EmailMetadata, user: User, db: Session, commit: bool = True
) -> tuple[EmailMetadata, str]:
    """Classify an email into one of the 7 canonical categories using AI."""
    provider = resolve_ai_provider(user.ai_provider_preference)
    category_name = "General"
    confidence = 0.85
    reason = "Classified automatically."

    if provider in ("gemini", "claude"):
        system_prompt = (
            "You are an email triage classifier. Classify the email into exactly ONE of: "
            f"{', '.join(VALID_CATEGORIES)}. "
            'Return strictly JSON: {"category": "<Category>", "confidence": 0.0-1.0, "reason": "<short reason>"}.'
        )
        user_prompt = (
            f"From: {email_record.sender_name} <{email_record.sender_email}>\n"
            f"Subject: {email_record.subject}\n"
            f"Snippet: {email_record.snippet}"
        )
        try:
            raw = _call_llm(provider, system_prompt, user_prompt)
            parsed = _extract_json_object(raw)
            candidate = str(parsed.get("category", "General")).strip()
            if candidate in VALID_CATEGORIES:
                category_name = candidate
            confidence = max(0.0, min(1.0, float(parsed.get("confidence", 0.88))))
            reason = str(parsed.get("reason", "AI semantic classification."))[:250]
        except Exception:
            category_name, confidence, reason = _heuristic_classify(
                email_record.subject, email_record.sender_email, email_record.snippet
            )
            provider = "mock"
    else:
        category_name, confidence, reason = _heuristic_classify(
            email_record.subject, email_record.sender_email, email_record.snippet
        )

    category_obj = db.query(EmailCategory).filter(EmailCategory.name == category_name).first()
    if category_obj:
        email_record.category_id = category_obj.id
    email_record.classification_confidence = round(confidence, 2)
    email_record.classification_reason = reason

    record_activity(
        db,
        user_id=user.id,
        event_type="ai_classify",
        entity_type="email",
        entity_id=email_record.id,
        description=f"Classified '{email_record.subject[:60]}' as {category_name} ({provider}).",
        metadata={"category": category_name, "confidence": confidence, "provider": provider},
        commit=False,
    )
    if commit:
        db.commit()
        db.refresh(email_record)
    return email_record, provider


def classify_unclassified_emails(user: User, db: Session) -> tuple[int, str]:
    """Classify all emails for the user that do not yet have a category."""
    unclassified = (
        db.query(EmailMetadata)
        .filter(EmailMetadata.user_id == user.id, EmailMetadata.category_id.is_(None))
        .all()
    )
    provider_used = resolve_ai_provider(user.ai_provider_preference)
    for rec in unclassified:
        _, provider_used = classify_email_record(rec, user, db, commit=False)
    if unclassified:
        db.commit()
    return len(unclassified), provider_used


def summarize_email_record(email_record: EmailMetadata, user: User, db: Session) -> tuple[dict, str]:
    """Summarize an email thread and extract action items, deadlines, and dates."""
    provider = resolve_ai_provider(user.ai_provider_preference)
    account = get_active_gmail_account(user.id, db) or email_record.gmail_account
    body_text, _, thread_msgs = fetch_full_email_content(account, email_record, db)

    thread_transcript = "\n\n---\n\n".join(
        f"From: {m['sender_name']} <{m['sender_email']}>\n{m['body_text']}"
        for m in thread_msgs
    ) or body_text

    if provider in ("gemini", "claude"):
        system_prompt = (
            "You are an executive email assistant. Summarize the email conversation and extract "
            "action items, deadlines, and important dates. Return strictly JSON with keys: "
            '"summary" (string), "key_points" (list of strings), "action_items" (list of strings), '
            '"deadlines" (list of strings), "important_dates" (list of strings).'
        )
        user_prompt = (
            f"Subject: {email_record.subject}\n"
            f"Conversation:\n{thread_transcript[:6000]}"
        )
        try:
            raw = _call_llm(provider, system_prompt, user_prompt)
            parsed = _extract_json_object(raw)
            summary_payload = {
                "summary": str(parsed.get("summary", ""))[:600],
                "key_points": [str(x) for x in parsed.get("key_points", [])][:6],
                "action_items": [str(x) for x in parsed.get("action_items", [])][:6],
                "deadlines": [str(x) for x in parsed.get("deadlines", [])][:5],
                "important_dates": [str(x) for x in parsed.get("important_dates", [])][:5],
            }
        except Exception:
            summary_payload = _heuristic_summarize(
                email_record.subject, email_record.sender_name, thread_transcript
            )
            provider = "mock"
    else:
        summary_payload = _heuristic_summarize(
            email_record.subject, email_record.sender_name, thread_transcript
        )

    email_record.ai_summary = summary_payload
    db.commit()
    db.refresh(email_record)

    record_activity(
        db,
        user_id=user.id,
        event_type="ai_summarize",
        entity_type="email",
        entity_id=email_record.id,
        description=f"Generated AI summary for '{email_record.subject[:60]}'.",
        metadata={"provider": provider, "action_items_count": len(summary_payload["action_items"])},
    )
    return summary_payload, provider


def generate_reply_draft(
    email_record: EmailMetadata,
    tone: str,
    instructions: Optional[str],
    user: User,
    db: Session,
) -> AIGeneratedDraft:
    """Generate and persist an editable AI reply draft (never auto-sends)."""
    provider = resolve_ai_provider(user.ai_provider_preference)
    account = get_active_gmail_account(user.id, db) or email_record.gmail_account
    body_text, _, _ = fetch_full_email_content(account, email_record, db)

    reply_subject = (
        email_record.subject
        if email_record.subject.lower().startswith("re:")
        else f"Re: {email_record.subject}"
    )

    if provider in ("gemini", "claude"):
        system_prompt = (
            f"You are drafting an email reply on behalf of {user.full_name}. "
            f"Use a {tone} tone. Return strictly JSON: "
            '{"subject": "<subject>", "body": "<reply body>"}.'
        )
        user_prompt = (
            f"Original From: {email_record.sender_name} <{email_record.sender_email}>\n"
            f"Subject: {email_record.subject}\n"
            f"Message:\n{body_text[:4000]}\n"
            f"Extra instructions: {instructions or 'None'}"
        )
        try:
            raw = _call_llm(provider, system_prompt, user_prompt)
            parsed = _extract_json_object(raw)
            reply_subject = str(parsed.get("subject") or reply_subject)[:500]
            reply_body = str(parsed.get("body") or "").strip()
            if not reply_body:
                raise ValueError("Empty LLM reply body")
        except Exception:
            reply_subject, reply_body = _heuristic_reply(
                email_record.sender_name, email_record.subject, body_text, tone, instructions
            )
            provider = "mock"
    else:
        reply_subject, reply_body = _heuristic_reply(
            email_record.sender_name, email_record.subject, body_text, tone, instructions
        )

    draft = AIGeneratedDraft(
        user_id=user.id,
        email_id=email_record.id,
        tone=tone,
        subject=reply_subject,
        body=reply_body,
        ai_provider=provider,
        status="draft",
    )
    db.add(draft)
    db.commit()
    db.refresh(draft)

    record_activity(
        db,
        user_id=user.id,
        event_type="ai_draft",
        entity_type="draft",
        entity_id=draft.id,
        description=f"Generated {tone} reply draft for '{email_record.subject[:60]}'.",
        metadata={"tone": tone, "provider": provider, "email_id": email_record.id},
    )
    return draft


def confirm_and_send_draft(
    draft: AIGeneratedDraft,
    confirmed: bool,
    subject_override: Optional[str],
    body_override: Optional[str],
    user: User,
    db: Session,
) -> AIGeneratedDraft:
    """Send an AI-generated draft ONLY when explicitly confirmed by the user."""
    if not confirmed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Explicit user confirmation (confirmed=true) is required before sending any email.",
        )

    if draft.status == "sent":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This draft has already been sent.",
        )

    if subject_override is not None:
        draft.subject = subject_override.strip()
    if body_override is not None:
        draft.body = body_override.strip()

    account = get_active_gmail_account(user.id, db)
    if not account:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="An active Gmail connection is required to send replies.",
        )

    email_record = draft.email
    send_gmail_reply(
        account=account,
        to_email=email_record.sender_email,
        subject=draft.subject,
        body=draft.body,
        thread_id=email_record.thread_id,
        db=db,
    )

    draft.status = "sent"
    draft.sent_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(draft)

    record_activity(
        db,
        user_id=user.id,
        event_type="email_sent",
        entity_type="draft",
        entity_id=draft.id,
        description=f"Sent confirmed reply to {email_record.sender_email} ({draft.subject[:50]}).",
        metadata={"email_id": email_record.id, "recipient": email_record.sender_email},
    )
    return draft
