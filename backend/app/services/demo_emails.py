"""Realistic multi-thread demo email fixtures for local development without OAuth keys."""

from datetime import datetime, timedelta, timezone


def get_demo_email_fixtures(user_email: str) -> list[dict]:
    """Return deterministic, multi-day realistic Gmail threads for safe demo mode."""
    now = datetime.now(timezone.utc)
    return [
        {
            "gmail_message_id": "demo-msg-101",
            "thread_id": "demo-thr-101",
            "sender_name": "Elena Vance (VP Engineering)",
            "sender_email": "elena.vance@acmecloud.io",
            "recipient_email": user_email,
            "subject": "URGENT: Production API Latency Spike & Incident Review by 4:00 PM",
            "snippet": "Team, our EU-West gateway p99 latency crossed 1800ms. Please audit connection pool limits and submit your RCA summary before 4:00 PM today.",
            "received_at": now - timedelta(hours=2),
            "is_read": False,
            "is_starred": True,
            "labels": ["INBOX", "IMPORTANT"],
            "body_text": (
                "Hi Team,\n\n"
                "At 11:20 UTC our EU-West API gateway experienced a p99 latency spike reaching 1,840ms "
                "following the v2.14 deployment.\n\n"
                "Action items:\n"
                "1. Audit PostgreSQL connection pool sizing in production config.\n"
                "2. Roll back the async middleware timeout change if error rate exceeds 1%.\n"
                "3. Submit your root-cause analysis (RCA) document by today 4:00 PM UTC.\n\n"
                "Incident bridge call starts at 2:30 PM UTC. Please confirm attendance.\n\n"
                "Best,\nElena Vance\nVP of Engineering, AcmeCloud"
            ),
            "thread_messages": [
                {
                    "message_id": "demo-msg-101-a",
                    "sender_name": "On-Call SRE Bot",
                    "sender_email": "alerts@acmecloud.io",
                    "recipient_email": user_email,
                    "sent_at": now - timedelta(hours=3),
                    "body_text": "[SEV-2 Alert] EU-West Gateway p99 latency > 1500ms for 10 minutes.",
                },
                {
                    "message_id": "demo-msg-101",
                    "sender_name": "Elena Vance (VP Engineering)",
                    "sender_email": "elena.vance@acmecloud.io",
                    "recipient_email": user_email,
                    "sent_at": now - timedelta(hours=2),
                    "body_text": (
                        "Hi Team,\n\n"
                        "At 11:20 UTC our EU-West API gateway experienced a p99 latency spike reaching 1,840ms "
                        "following the v2.14 deployment.\n\n"
                        "Action items:\n"
                        "1. Audit PostgreSQL connection pool sizing in production config.\n"
                        "2. Roll back the async middleware timeout change if error rate exceeds 1%.\n"
                        "3. Submit your root-cause analysis (RCA) document by today 4:00 PM UTC.\n\n"
                        "Incident bridge call starts at 2:30 PM UTC. Please confirm attendance.\n\n"
                        "Best,\nElena Vance"
                    ),
                },
            ],
        },
        {
            "gmail_message_id": "demo-msg-102",
            "thread_id": "demo-thr-102",
            "sender_name": "Marcus Chen",
            "sender_email": "marcus.chen@northstar.dev",
            "recipient_email": user_email,
            "subject": "Q4 Architecture Roadmap Sign-off & Sprint Planning",
            "snippet": "Attached are the updated microservices milestones. Could you review the OAuth token vault section before Friday's planning meeting?",
            "received_at": now - timedelta(hours=6),
            "is_read": False,
            "is_starred": True,
            "labels": ["INBOX"],
            "body_text": (
                "Hi,\n\n"
                "Thanks for drafting the initial API architecture spec. I've updated the Q4 roadmap "
                "milestones and highlighted two areas for your sign-off:\n\n"
                "- Token encryption key rotation schedule (targeting December 18).\n"
                "- Background job queue SLA metrics for webhook ingestion.\n\n"
                "Could you review the document and leave comments by Thursday 5:00 PM so we can lock "
                "scope in Friday's sprint planning?\n\n"
                "Cheers,\nMarcus"
            ),
            "thread_messages": [],
        },
        {
            "gmail_message_id": "demo-msg-103",
            "thread_id": "demo-thr-103",
            "sender_name": "Priya Sharma",
            "sender_email": "priya.sharma@techrecruit.io",
            "recipient_email": user_email,
            "subject": "Interview Confirmation: Senior Full Stack Engineer — Next Tuesday",
            "snippet": "We are thrilled to confirm your technical architecture round scheduled for Tuesday at 10:30 AM IST. Calendar invite enclosed.",
            "received_at": now - timedelta(days=1, hours=2),
            "is_read": False,
            "is_starred": False,
            "labels": ["INBOX", "IMPORTANT"],
            "body_text": (
                "Hello,\n\n"
                "Thank you for completing the take-home system design challenge! Our engineering panel "
                "was very impressed with your FastAPI and React architecture.\n\n"
                "Your final technical interview is confirmed for Tuesday at 10:30 AM IST.\n"
                "Please upload your portfolio links by Monday 6:00 PM if you have any updates.\n\n"
                "Warm regards,\nPriya Sharma\nTalent Partner"
            ),
            "thread_messages": [],
        },
        {
            "gmail_message_id": "demo-msg-104",
            "thread_id": "demo-thr-104",
            "sender_name": "Linear Digest",
            "sender_email": "notifications@linear.app",
            "recipient_email": user_email,
            "subject": "[ENG-412] Assigned to you: Implement AI Draft Preview Modal",
            "snippet": "Marcus Chen assigned ENG-412 to you and set priority to High. Due date: Dec 15.",
            "received_at": now - timedelta(days=1, hours=8),
            "is_read": True,
            "is_starred": False,
            "labels": ["INBOX"],
            "body_text": (
                "Issue ENG-412: Implement AI Draft Preview Modal\n"
                "Status: In Progress | Priority: High | Due: December 15\n\n"
                "Description: Ensure users can edit generated replies and must click Confirm & Send "
                "before any message is dispatched through the Gmail API."
            ),
            "thread_messages": [],
        },
        {
            "gmail_message_id": "demo-msg-105",
            "thread_id": "demo-thr-105",
            "sender_name": "Maya Kapoor",
            "sender_email": "maya.kapoor@gmail.com",
            "recipient_email": user_email,
            "subject": "Weekend hiking trip & dinner plans on Saturday?",
            "snippet": "Hey! A few of us are heading to Nandi Hills early Saturday morning and grabbing brunch afterwards. Are you in?",
            "received_at": now - timedelta(days=2, hours=4),
            "is_read": True,
            "is_starred": False,
            "labels": ["INBOX"],
            "body_text": (
                "Hey!\n\n"
                "Long time no catch up! Sam, Riya, and I are planning a sunrise hike this Saturday, "
                "leaving around 5:30 AM, followed by breakfast.\n\n"
                "Let me know by Thursday night if you'd like to join so we can book the carpool!\n\n"
                "Best,\nMaya"
            ),
            "thread_messages": [],
        },
        {
            "gmail_message_id": "demo-msg-106",
            "thread_id": "demo-thr-106",
            "sender_name": "Stripe Billing",
            "sender_email": "receipts@stripe.com",
            "recipient_email": user_email,
            "subject": "Your SmartMail Cloud Infrastructure Receipt #INV-2026-8841",
            "snippet": "Payment of $29.00 succeeded on Dec 8. Download your PDF invoice from the billing portal.",
            "received_at": now - timedelta(days=2, hours=14),
            "is_read": True,
            "is_starred": False,
            "labels": ["INBOX"],
            "body_text": (
                "Receipt from CloudHost Pro\n"
                "Amount paid: $29.00 USD\n"
                "Invoice: #INV-2026-8841\n"
                "Billing period: Dec 8, 2026 – Jan 8, 2027\n\n"
                "No action is required."
            ),
            "thread_messages": [],
        },
        {
            "gmail_message_id": "demo-msg-107",
            "thread_id": "demo-thr-107",
            "sender_name": "Figma Weekly Newsletter",
            "sender_email": "newsletter@figma.com",
            "recipient_email": user_email,
            "subject": "50% Off Annual Design Systems Workshop + New Auto-Layout Tips",
            "snippet": "Level up your component tokens with our winter sale — 50% off ends Sunday midnight!",
            "received_at": now - timedelta(days=3, hours=5),
            "is_read": True,
            "is_starred": False,
            "labels": ["INBOX", "PROMOTIONS"],
            "body_text": (
                "Figma Weekly Digest\n\n"
                "Explore 12 new auto-layout patterns used by Linear and Stripe design teams.\n"
                "Special offer: Use code WINTER50 for 50% off our Design Tokens Bootcamp before Sunday."
            ),
            "thread_messages": [],
        },
        {
            "gmail_message_id": "demo-msg-108",
            "thread_id": "demo-thr-108",
            "sender_name": "CloudRewards Desk",
            "sender_email": "winner-claim@promo-prize-alert.biz",
            "recipient_email": user_email,
            "subject": "CONGRATULATIONS! Claim your $5,000 Crypto Bonus Immediately",
            "snippet": "You have been randomly selected! Click here within 15 minutes and verify your bank details to claim.",
            "received_at": now - timedelta(days=4, hours=3),
            "is_read": True,
            "is_starred": False,
            "labels": ["INBOX"],
            "body_text": (
                "URGENT WINNER NOTIFICATION!\n\n"
                "You won $5,000 in our exclusive giveaway! Click the link immediately to verify "
                "your banking credentials before your bonus expires."
            ),
            "thread_messages": [],
        },
        {
            "gmail_message_id": "demo-msg-109",
            "thread_id": "demo-thr-109",
            "sender_name": "Dr. Ananya Rao",
            "sender_email": "ananya.rao@university.edu",
            "recipient_email": user_email,
            "subject": "Contract & Research Grant Renewal Deadline — December 20",
            "snippet": "Please sign and return Appendix B of the fellowship agreement before December 20 to avoid payroll delays.",
            "received_at": now - timedelta(days=5, hours=1),
            "is_read": False,
            "is_starred": False,
            "labels": ["INBOX", "IMPORTANT"],
            "body_text": (
                "Dear Researcher,\n\n"
                "This is a friendly reminder that the annual fellowship renewal paperwork (Appendix B) "
                "is due on December 20.\n\n"
                "Action item: Sign page 4 and email the scanned copy to grants@university.edu.\n\n"
                "Regards,\nDr. Ananya Rao"
            ),
            "thread_messages": [],
        },
        {
            "gmail_message_id": "demo-msg-110",
            "thread_id": "demo-thr-110",
            "sender_name": "GitHub Security",
            "sender_email": "noreply@github.com",
            "recipient_email": user_email,
            "subject": "[GitHub] Dependabot alert: 1 moderate vulnerability in frontend lockfile",
            "snippet": "Dependabot opened a pull request to upgrade transitive dependency in smartmail-ai.",
            "received_at": now - timedelta(days=6, hours=2),
            "is_read": True,
            "is_starred": False,
            "labels": ["INBOX"],
            "body_text": (
                "Dependabot Alert Summary\n\n"
                "Repository: smartmail-ai\n"
                "Severity: Moderate\n"
                "Recommended action: Review and merge automated PR #48 during next maintenance window."
            ),
            "thread_messages": [],
        },
    ]
