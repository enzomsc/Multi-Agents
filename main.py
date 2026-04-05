import asyncio
import logging
from typing import Optional

from .agents.orchestrator import AgentOrchestrator
from .config.settings import Settings
from .utils.logger import setup_logger

logger = setup_logger(__name__)


async def main(user_input: Optional[str] = None) -> None:
    settings = Settings()
    orchestrator = AgentOrchestrator(settings)

    await orchestrator.initialize()

    sample_inputs = [
        "Schedule a team standup meeting tomorrow at 9am for 30 minutes with the engineering team.",
        "Sort my inbox: I have emails from newsletter@medium.com, boss@company.com about Q4 review, "
        "and spam@promo.io offering discounts.",
        "I need to book a dentist appointment next Monday at 2pm and also deal with 5 unread emails.",
    ]

    inputs = [user_input] if user_input else sample_inputs

    for idx, task in enumerate(inputs, 1):
        logger.info(f"\n{'='*60}")
        logger.info(f"Task {idx}: {task}")
        logger.info("=" * 60)
        result = await orchestrator.run(task)
        print(f"\n[Result {idx}]\n{result}\n")

    await orchestrator.shutdown()


if __name__ == "__main__":
    asyncio.run(main())