"""Abstract base agents"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, List

from langchain.agents import AgentExecutor
from langchain.memory import ConversationBufferWindowMemory
from langchain_core.tools import BaseTool
from langchain_google_genai import ChatGoogleGenerativeAI

from ..config.settings import Settings
from ..utils.logger import setup_logger


class BaseAgent(ABC):
    """
    Subclasses declare their tools and system prompt.
    """

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.logger = setup_logger(self.__class__.__name__)
        self._executor: AgentExecutor | None = None

    @property
    @abstractmethod
    def name(self) -> str:
        """Human-readable agent name."""

    @property
    @abstractmethod
    def system_prompt(self) -> str:
        """System-level instructions for the LLM."""

    @abstractmethod
    def build_tools(self) -> List[BaseTool]:
        """Return the list of LangChain tools this agent uses."""


    def _build_llm(self) -> ChatGoogleGenerativeAI:
        return ChatGoogleGenerativeAI(
            model=self.settings.llm_model,
            temperature=self.settings.llm_temperature,
            max_tokens=self.settings.llm_max_tokens,
            gemini_api_key=self.settings.gemini_api_key.get_secret_value(),
        )

    def _build_memory(self) -> ConversationBufferWindowMemory:
        return ConversationBufferWindowMemory(
            k=self.settings.memory_window_size,
            memory_key="chat_history",
            return_messages=True,
        )

    def build(self) -> "BaseAgent":
        """Construct the AgentExecutor. Call once before `run()`."""
        from langchain.agents import create_agent
        from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder

        llm = self._build_llm()
        tools = self.build_tools()
        memory = self._build_memory()

        prompt = ChatPromptTemplate.from_messages([
            ("system", self.system_prompt),
            MessagesPlaceholder("chat_history", optional=True),
            ("human", "{input}"),
            MessagesPlaceholder("agent_scratchpad"),
        ])

        agent = create_agent(llm=llm, tools=tools, prompt=prompt)
        self._executor = AgentExecutor(
            agent=agent,
            tools=tools,
            memory=memory,
            max_iterations=self.settings.agent_max_iterations,
            verbose=self.settings.agent_verbose,
            return_intermediate_steps=True,
            handle_parsing_errors=True,
        )
        self.logger.info("agent_built", agent=self.name, tools=[t.name for t in tools])
        return self

    async def run(self, task: str) -> str:
        """Execute a task and return the agent's final response."""
        if self._executor is None:
            raise RuntimeError(f"Agent '{self.name}' not built. Call .build() first.")
        self.logger.info("agent_run_start", agent=self.name, task=task[:120])
        try:
            result = await self._executor.ainvoke({"input": task})
            output: str = result.get("output", "No output.")
            self.logger.info("agent_run_complete", agent=self.name)
            return output
        except Exception as exc:
            self.logger.exception("agent_run_error", agent=self.name)
            return f"[{self.name}] Error: {exc}"