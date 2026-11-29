"""Every ask-box limit, in one place. The model, key and provider are in app/config/llm.py."""

# ---------------------------------------------------------------- model calls
LLM_TIMEOUT_S = 20              # one model call
LLM_SDK_RETRIES = 0             # the agent retries instead: the SDKs don't know about our time limit
LLM_RETRY_PAUSE_S = 1           # before the one retry after a connection problem or 5xx
TURN_DEADLINE_S = 75            # no new model call starts after this. Long enough to wait out a per-minute limit
MAX_STEPS = 6                   # model calls per question (look up, look up again, answer, one correction)
MAX_TOOL_CALLS_PER_STEP = 4

# ---------------------------------------------------------------- input limits
MAX_QUESTION_CHARS = 500
RATE_LIMIT_REQUESTS = 10        # per client address...
RATE_LIMIT_WINDOW_S = 60        # ...per minute (each question can cost several model calls)

# ---------------------------------------------------------------- chat memory (this chat only, never saved)
MEMORY_MAX_TURNS = 6            # enough for follow-ups; older turns drop off
MEMORY_TTL_S = 30 * 60          # forgotten after 30 idle minutes
MEMORY_MAX_SESSIONS = 500       # least recently used chat is dropped first

# ---------------------------------------------------------------- suggested next questions
MAX_SUGGESTIONS = 3

# ---------------------------------------------------------------- generated SQL
SQL_MAX_CHARS = 2000
SQL_MAX_ROWS = 50
SQL_TIMEOUT_S = 2.0
SQL_MAX_CELL_CHARS = 200
