"""
AgentOrchestrator
Routes user requests to CalendarEventAgent or EmailSortingAgent.
Supports parallel execution when both are needed.
"""

from __future__ import annotations

import asyncio
import re
from typing import List, Tuple

from .base_agent import BaseAgent
from .calendar_agent import CalendarEventAgent
from .email_agent import EmailSortingAgent
from ..config.settings import Settings
from ..utils.logger import setup_logger

logger = setup_logger(__name__)

CALENDAR_KEYWORDS = re.compile(
    r"\b(schedule|meeting|appointment|calendar|book|remind|event|standup|"
    r"call|session|sync|reschedule|cancel event)\b",
    re.IGNORECASE,
)
EMAIL_KEYWORDS = re.compile(
    r"\b(email|inbox|mail|unread|sort|label|newsletter|spam|gmail|"
    r"message|reply|forward|archive)\b",
    re.IGNORECASE,
)


class AgentOrchestrator:
    """
    Strategy:
    1. Classify user intent with regex (fast).
    2. If ambiguous, fall back to a lightweight LLM classification call.
    3. Dispatch to one or both agents (concurrent if both needed).
    4. Merge and return results.
    """

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._calendar_agent: CalendarEventAgent | None = None
        self._email_agent: EmailSortingAgent | None = None

    async def initialize(self) -> None:
        """Build all agents"""
        logger.info("orchestrator_initialising")
        loop = asyncio.get_event_loop()

        cal = CalendarEventAgent(self.settings)
        email = EmailSortingAgent(self.settings)

        await asyncio.gather(
            loop.run_in_executor(None, cal.build),
            loop.run_in_executor(None, email.build),
        )

        self._calendar_agent = cal
        self._email_agent = email
        logger.info("orchestrator_ready")

    async def shutdown(self) -> None:
        logger.info("orchestrator_shutdown")


    def _classify_intent(self, task: str) -> Tuple[bool, bool]:
        """
        Intent classification
        Returns (needs_calendar, needs_email).
        """
        needs_cal = bool(CALENDAR_KEYWORDS.search(task))
        needs_email = bool(EMAIL_KEYWORDS.search(task))

        if not needs_cal and not needs_email:
            # Fallback: default to both if unclear
            logger.warning("intent_unclear", task=task[:80])
            needs_cal = True
            needs_email = True

        return needs_cal, needs_email


    async def run(self, task: str) -> str:
        """
        Dispatch
        """
        needs_cal, needs_email = self._classify_intent(task)

        agents: List[Tuple[str, BaseAgent]] = []
        if needs_cal and self._calendar_agent:
            agents.append(("Calendar Agent", self._calendar_agent))
        if needs_email and self._email_agent:
            agents.append(("Email Agent", self._email_agent))

        if not agents:
            return "No suitable agent found for this task."

        if len(agents) == 1:
            label, agent = agents[0]
            result = await agent.run(task)
            return f"{label}:\n{result}"

        # Run both agents concurrently
        logger.info("dispatching_to_multiple_agents", count=len(agents))
        tasks = [agent.run(task) for _, agent in agents]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        sections: List[str] = []
        for (label, _), res in zip(agents, results):
            if isinstance(res, Exception):
                sections.append(f"{label}:\n❌ Error — {res}")
            else:
                sections.append(f"{label}:\n{res}")

        return "\n\n" + ("\n" + "─" * 50 + "\n").join(sections)