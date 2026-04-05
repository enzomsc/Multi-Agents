# LangChain Multi-Agent System
### Calendar Event Agent · Email Sorting Agent

A production-grade Python application using **LangChain** to orchestrate two specialised AI agents that connect to real Google APIs.

---

## Architecture

```
main.py
  └── AgentOrchestrator          ← routes tasks, runs agents concurrently
        ├── CalendarEventAgent   ← schedules events in Google Calendar
        │     ├── CreateCalendarEventTool
        │     └── ListCalendarEventsTool
        └── EmailSortingAgent    ← fetches & labels Gmail messages
              ├── FetchEmailsTool
              ├── SortEmailsTool
              └── LabelEmailTool
```

**Flow:**
1. User sends a natural-language task.
2. The Orchestrator classifies intent (calendar / email / both) via keyword matching.
3. Relevant agents are invoked — concurrently when both are needed.
4. Each agent uses `create_openai_tools_agent` with `ConversationBufferWindowMemory`.
5. Results are merged and returned.

---

## Project Structure

```
Multi-Agents/
├── main.py                    # Entry point
├── agents/
│   ├── base_agent.py          # Abstract base — LLM, memory, executor setup
│   ├── calendar_agent.py      # CalendarEventAgent
│   ├── email_agent.py         # EmailSortingAgent
│   └── orchestrator.py        # AgentOrchestrator — routing + concurrency
├── tools/
│   ├── calendar_tools.py      # Google Calendar API wrappers
│   └── email_tools.py         # Gmail API wrappers
├── config/
│   └── settings.py            # Pydantic-settings — env-driven config
├── utils/
│   ├── logger.py              # structlog structured logger
│   └── date_utils.py          # Natural language date/time parser
├── credentials/               # Git-ignored — place Google OAuth files here
├── logs/                      # Git-ignored — runtime logs
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
└── Makefile
```

---

## Prerequisites

- Python 3.11+
- An **Google Gemini API key**
- A **Google Cloud project** with Calendar API + Gmail API enabled
- OAuth 2.0 Desktop credentials (`google_credentials.json`)

---

## Setup

### 1. Clone & install

```bash
git clone <repo>
cd Multi-Agents
make install          
```

### 2. Configure environment

Edit `.env`:

```dotenv
GEMINI_API_KEY=...
GOOGLE_CALENDAR_CREDENTIALS_FILE=credentials/google_credentials.json
GOOGLE_TOKEN_FILE=credentials/google_token.json
```

### 3. Google OAuth setup

1. Go to [Google Cloud Console](https://console.cloud.google.com/).
2. Enable **Google Calendar API** and **Gmail API**.
3. Create **OAuth 2.0 Desktop App** credentials.
4. Download the JSON → save as `credentials/google_credentials.json`.
5. On first run, a browser window will open for OAuth consent. The token is cached automatically.

---

## Running

```bash
# Run with sample tasks
make run

# Or directly
python main.py
```

### Example interactions

```
Task: "Schedule a team standup tomorrow at 9am for 30 minutes"
→ CalendarEventAgent creates the event and confirms.

Task: "Sort my unread inbox"
→ EmailSortingAgent fetches, classifies, and labels each email.

Task: "Book a dentist appointment Monday at 2pm and clean up my inbox"
→ Both agents run concurrently.
```

---


## Docker

```bash
make docker-build
make docker-run

# With optional Redis (for future distributed memory)
make docker-run-full
```

Credentials are mounted read-only via a volume; logs persist on the host.

---

