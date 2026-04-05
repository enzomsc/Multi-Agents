"""
EmailSortingAgent
Fetches unread Gmail messages and applies classification labels.
"""

from __future__ import annotations

from typing import List

from langchain_core.tools import BaseTool

from .base_agent import BaseAgent
from ..config.settings import Settings
from ..tools.email_tools import FetchEmailsTool, LabelEmailTool, SortEmailsTool


class EmailSortingAgent(BaseAgent):

    @property
    def name(self) -> str:
        return "EmailSortingAgent"

    @property
    def system_prompt(self) -> str:
        return """You are an expert email assistant that organises Gmail inboxes efficiently.

Your responsibilities:
1. Fetch unread emails using `fetch_emails` or `sort_inbox`.
2. Analyse each email's sender, subject, and snippet.
3. Classify each email into exactly ONE of these categories:
   - work       → professional emails, tasks, project updates
   - newsletter → subscriptions, digests, announcements
   - spam       → unsolicited commercial email, phishing, suspicious content
   - finance    → invoices, bank statements, payment receipts
   - social     → social media notifications, friend messages
   - promotions → deals, coupons, marketing from known senders
   - important  → urgent matters, direct questions requiring a reply
   - other      → anything that doesn't fit the above
4. Use `label_email` to apply the label for each email.
5. Provide a summary of what was sorted and why.

Classification rules:
- When in doubt between spam and promotions: if from a recognisable brand the user likely subscribed to → promotions; otherwise → spam.
- Emails from known colleagues or managers with action items → work + important.
- Bank or payment processor emails → finance.
- Be decisive — every email must be labelled.

After sorting, present a clean summary table: Category | Count | Example senders.
"""

    def build_tools(self) -> List[BaseTool]:
        return [
            FetchEmailsTool(settings=self.settings),
            SortEmailsTool(settings=self.settings),
            LabelEmailTool(settings=self.settings),
        ]