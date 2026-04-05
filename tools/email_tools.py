"""
Gmail Tools
Fetches and labels/moves emails via the Gmail API.
"""

from __future__ import annotations

import base64
import json
from email import message_from_bytes
from typing import Any, Dict, List, Optional, Type

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from langchain.tools import BaseTool
from pydantic import BaseModel, Field

from ..config.settings import Settings
from ..utils.logger import setup_logger

logger = setup_logger(__name__)

SCOPES = [
    "https://www.googleapis.com/auth/gmail.modify",
    "https://www.googleapis.com/auth/gmail.labels",
]

CATEGORIES: Dict[str, str] = {
    "work": "Work",
    "newsletter": "Newsletters",
    "spam": "Spam",
    "finance": "Finance",
    "social": "Social",
    "promotions": "Promotions",
    "important": "Important",
    "other": "Other",
}

# Input Schemas

class FetchEmailsInput(BaseModel):
    max_results: int = Field(10, ge=1, le=50, description="Number of emails to fetch")
    query: str = Field("is:unread", description="Gmail search query")


class LabelEmailInput(BaseModel):
    message_id: str = Field(..., description="Gmail message ID")
    category: str = Field(..., description=f"Category: {', '.join(CATEGORIES.keys())}")


class SortEmailsInput(BaseModel):
    max_results: int = Field(
        10, ge=1, le=50, description="Number of unread emails to sort"
    )

# Gmail Service

class GmailService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._service: Any = None
        self._label_cache: Dict[str, str] = {}

    def _authenticate(self) -> Credentials:
        creds: Optional[Credentials] = None
        token_path = self.settings.google_token_file
        creds_path = self.settings.google_calendar_credentials_file

        try:
            creds = Credentials.from_authorized_user_file(token_path, SCOPES)
        except (FileNotFoundError, ValueError):
            pass

        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                flow = InstalledAppFlow.from_client_secrets_file(creds_path, SCOPES)
                creds = flow.run_local_server(port=0)
            with open(token_path, "w") as fh:
                fh.write(creds.to_json())

        return creds

    @property
    def service(self) -> Any:
        if self._service is None:
            creds = self._authenticate()
            self._service = build("gmail", "v1", credentials=creds)
        return self._service

    def get_or_create_label(self, name: str) -> str:
        if name in self._label_cache:
            return self._label_cache[name]

        labels = self.service.users().labels().list(userId="me").execute()
        for lbl in labels.get("labels", []):
            if lbl["name"].lower() == name.lower():
                self._label_cache[name] = lbl["id"]
                return lbl["id"]

        new_label = (
            self.service.users()
            .labels()
            .create(userId="me", body={"name": name, "labelListVisibility": "labelShow",
                                        "messageListVisibility": "show"})
            .execute()
        )
        label_id: str = new_label["id"]
        self._label_cache[name] = label_id
        return label_id

    def fetch_messages(self, query: str, max_results: int) -> List[Dict[str, Any]]:
        result = (
            self.service.users()
            .messages()
            .list(userId="me", q=query, maxResults=max_results)
            .execute()
        )
        messages = []
        for msg_ref in result.get("messages", []):
            msg = (
                self.service.users()
                .messages()
                .get(userId="me", id=msg_ref["id"], format="metadata",
                     metadataHeaders=["From", "Subject", "Date"])
                .execute()
            )
            messages.append(msg)
        return messages

    def apply_label(self, message_id: str, label_id: str) -> None:
        self.service.users().messages().modify(
            userId="me",
            id=message_id,
            body={"addLabelIds": [label_id]},
        ).execute()

    @staticmethod
    def extract_metadata(msg: Dict[str, Any]) -> Dict[str, str]:
        headers = {h["name"]: h["value"] for h in msg.get("payload", {}).get("headers", [])}
        return {
            "id": msg["id"],
            "from": headers.get("From", "unknown"),
            "subject": headers.get("Subject", "(no subject)"),
            "date": headers.get("Date", ""),
            "snippet": msg.get("snippet", ""),
        }


# LangChain Tools

class FetchEmailsTool(BaseTool):
    name: str = "fetch_emails"
    description: str = (
        "Fetches emails from Gmail inbox. Returns sender, subject, snippet. "
        "Use before sorting to understand what emails exist."
    )
    args_schema: Type[BaseModel] = FetchEmailsInput

    settings: Settings = Field(exclude=True)
    _gmail: Optional[GmailService] = None

    def __init__(self, settings: Settings, **kwargs: Any) -> None:
        super().__init__(settings=settings, **kwargs)
        self._gmail = GmailService(settings)

    def _run(self, max_results: int = 10, query: str = "is:unread") -> str:
        try:
            messages = self._gmail.fetch_messages(query, max_results)
            if not messages:
                return "No emails found matching the query."

            lines = [f"📬 Found {len(messages)} email(s):"]
            for msg in messages:
                meta = self._gmail.extract_metadata(msg)
                lines.append(
                    f"  ID:{meta['id']} | From:{meta['from']} | "
                    f"Subject:{meta['subject']} | {meta['snippet'][:80]}"
                )
            return "\n".join(lines)
        except HttpError as exc:
            logger.error("gmail_fetch_error", error=str(exc))
            return f"Gmail API error: {exc}"

    async def _arun(self, **kwargs: Any) -> str:
        import asyncio
        return await asyncio.get_event_loop().run_in_executor(
            None, lambda: self._run(**kwargs)
        )


class LabelEmailTool(BaseTool):
    name: str = "label_email"
    description: str = (
        "Applies a category label to a Gmail message. "
        f"Available categories: {', '.join(CATEGORIES.keys())}. "
        "Use after deciding the category of an email."
    )
    args_schema: Type[BaseModel] = LabelEmailInput

    settings: Settings = Field(exclude=True)
    _gmail: Optional[GmailService] = None

    def __init__(self, settings: Settings, **kwargs: Any) -> None:
        super().__init__(settings=settings, **kwargs)
        self._gmail = GmailService(settings)

    def _run(self, message_id: str, category: str) -> str:
        try:
            cat = category.lower()
            label_name = CATEGORIES.get(cat, "Other")
            label_id = self._gmail.get_or_create_label(label_name)
            self._gmail.apply_label(message_id, label_id)
            logger.info("email_labelled", message_id=message_id, category=cat)
            return f"✅ Email {message_id} labelled as '{label_name}'."
        except HttpError as exc:
            return f"Gmail API error: {exc}"

    async def _arun(self, **kwargs: Any) -> str:
        import asyncio
        return await asyncio.get_event_loop().run_in_executor(
            None, lambda: self._run(**kwargs)
        )


class SortEmailsTool(BaseTool):
    """
    High-level convenience tool: fetch + classify + label in one shot.
    The LLM-based classification is handled inside the EmailSortingAgent,
    but this tool wraps the fetch step for the orchestrator.
    """

    name: str = "sort_inbox"
    description: str = (
        "Fetches unread emails and returns their metadata for classification. "
        "Use this as the first step when asked to sort/organise the inbox."
    )
    args_schema: Type[BaseModel] = SortEmailsInput

    settings: Settings = Field(exclude=True)
    _gmail: Optional[GmailService] = None

    def __init__(self, settings: Settings, **kwargs: Any) -> None:
        super().__init__(settings=settings, **kwargs)
        self._gmail = GmailService(settings)

    def _run(self, max_results: int = 10) -> str:
        tool = FetchEmailsTool(settings=self.settings)
        return tool._run(max_results=max_results, query="is:unread")

    async def _arun(self, max_results: int = 10) -> str:
        import asyncio
        return await asyncio.get_event_loop().run_in_executor(
            None, lambda: self._run(max_results)
        )