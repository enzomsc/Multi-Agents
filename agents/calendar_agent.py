"""
Parses natural-language scheduling requests and writes them to Google Calendar.
"""

from __future__ import annotations

from typing import List

from langchain_core.tools import BaseTool

from .base_agent import BaseAgent
from ..config.settings import Settings
from ..tools.calendar_tools import CreateCalendarEventTool, ListCalendarEventsTool


class CalendarEventAgent(BaseAgent):

    @property
    def name(self) -> str:
        return "CalendarEventAgent"

    @property
    def system_prompt(self) -> str:
        return """You are a professional scheduling assistant with access to Google Calendar.

Your responsibilities:
1. Parse natural-language scheduling requests from the user.
2. Extract: event title, date/time, duration, attendees, location, and description.
3. Use `create_calendar_event` to write the event to the user's calendar.
4. Use `list_calendar_events` to check for scheduling conflicts before booking.
5. Always confirm the event details before creating.
6. If information is ambiguous, make a reasonable assumption and state it clearly.

Guidelines:
- Default timezone is UTC unless the user specifies otherwise.
- Default duration is 1 hour.
- Default time is 9:00 AM if no time is given.
- Be concise but thorough in your confirmations.
- If a conflict is detected, mention it and proceed unless told not to.
"""

    def build_tools(self) -> List[BaseTool]:
        return [
            CreateCalendarEventTool(settings=self.settings),
            ListCalendarEventsTool(settings=self.settings),
        ]