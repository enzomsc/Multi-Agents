from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional, Type

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from langchain.tools import BaseTool
from pydantic import BaseModel, Field

from ..config.settings import Settings
from ..utils.date_utils import parse_natural_date, parse_duration_minutes
from ..utils.logger import setup_logger

logger = setup_logger(__name__)

SCOPES = ["https://www.googleapis.com/auth/calendar"]



class CreateEventInput(BaseModel):
    title: str = Field(..., description="Event title / summary")
    start_time: str = Field(
        ..., description="Natural language start time, e.g. 'tomorrow at 3pm'"
    )
    duration: str = Field(
        "1 hour", description="Duration, e.g. '30 minutes', '2 hours'"
    )
    description: Optional[str] = Field(None, description="Optional event description")
    attendees: Optional[str] = Field(
        None, description="Comma-separated attendee emails"
    )
    location: Optional[str] = Field(None, description="Physical or virtual location")


class ListEventsInput(BaseModel):
    days_ahead: int = Field(7, ge=1, le=30, description="Number of days to look ahead")



class GoogleCalendarService:

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._service: Any = None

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
            self._service = build("calendar", "v3", credentials=creds)
        return self._service

    def create_event(self, body: Dict[str, Any]) -> Dict[str, Any]:
        return (
            self.service.events()
            .insert(calendarId=self.settings.google_calendar_id, body=body)
            .execute()
        )

    def list_events(self, time_min: str, time_max: str) -> list[Dict[str, Any]]:
        result = (
            self.service.events()
            .list(
                calendarId=self.settings.google_calendar_id,
                timeMin=time_min,
                timeMax=time_max,
                singleEvents=True,
                orderBy="startTime",
            )
            .execute()
        )
        return result.get("items", [])


class CreateCalendarEventTool(BaseTool):
    name: str = "create_calendar_event"
    description: str = (
        "Creates a new event in Google Calendar. "
        "Use when the user wants to schedule, book, or add an event/meeting/appointment."
    )
    args_schema: Type[BaseModel] = CreateEventInput

    settings: Settings = Field(exclude=True)
    _cal_service: Optional[GoogleCalendarService] = None

    def __init__(self, settings: Settings, **kwargs: Any) -> None:
        super().__init__(settings=settings, **kwargs)
        self._cal_service = GoogleCalendarService(settings)

    def _run(
        self,
        title: str,
        start_time: str,
        duration: str = "1 hour",
        description: Optional[str] = None,
        attendees: Optional[str] = None,
        location: Optional[str] = None,
    ) -> str:
        try:
            dt_start = parse_natural_date(start_time)
            if dt_start is None:
                return "Error: could not parse start time."

            duration_mins = parse_duration_minutes(duration)
            dt_end = dt_start + timedelta(minutes=duration_mins)

            body: Dict[str, Any] = {
                "summary": title,
                "start": {"dateTime": dt_start.isoformat(), "timeZone": "UTC"},
                "end": {"dateTime": dt_end.isoformat(), "timeZone": "UTC"},
            }
            if description:
                body["description"] = description
            if location:
                body["location"] = location
            if attendees:
                body["attendees"] = [
                    {"email": e.strip()} for e in attendees.split(",") if e.strip()
                ]

            event = self._cal_service.create_event(body)
            logger.info("calendar_event_created", event_id=event.get("id"), title=title)
            return (
                f"Event created: '{title}' on "
                f"{dt_start.strftime('%A, %B %d %Y at %H:%M UTC')} "
                f"(duration: {duration_mins} min). "
                f"Event ID: {event.get('id')}"
            )
        except HttpError as exc:
            logger.error("calendar_api_error", error=str(exc))
            return f"Google Calendar API error: {exc}"
        except Exception as exc:
            logger.exception("create_event_unexpected_error")
            return f"Unexpected error: {exc}"

    async def _arun(self, *args: Any, **kwargs: Any) -> str:
        import asyncio
        return await asyncio.get_event_loop().run_in_executor(
            None, lambda: self._run(*args, **kwargs)
        )


class ListCalendarEventsTool(BaseTool):
    name: str = "list_calendar_events"
    description: str = (
        "Lists upcoming Google Calendar events. "
        "Use to check availability or show scheduled events."
    )
    args_schema: Type[BaseModel] = ListEventsInput

    settings: Settings = Field(exclude=True)
    _cal_service: Optional[GoogleCalendarService] = None

    def __init__(self, settings: Settings, **kwargs: Any) -> None:
        super().__init__(settings=settings, **kwargs)
        self._cal_service = GoogleCalendarService(settings)

    def _run(self, days_ahead: int = 7) -> str:
        try:
            now = datetime.now(tz=timezone.utc)
            time_max = now + timedelta(days=days_ahead)
            events = self._cal_service.list_events(
                now.isoformat(), time_max.isoformat()
            )
            if not events:
                return f"No events in the next {days_ahead} days."

            lines = [f"📅 Upcoming events (next {days_ahead} days):"]
            for ev in events:
                start = ev.get("start", {}).get("dateTime", ev.get("start", {}).get("date", "?"))
                lines.append(f"  • {ev.get('summary', 'No title')} — {start}")
            return "\n".join(lines)
        except HttpError as exc:
            return f"Google Calendar API error: {exc}"
        except Exception as exc:
            logger.exception("list_events_error")
            return f"Unexpected error: {exc}"

    async def _arun(self, days_ahead: int = 7) -> str:
        import asyncio
        return await asyncio.get_event_loop().run_in_executor(
            None, lambda: self._run(days_ahead)
        )