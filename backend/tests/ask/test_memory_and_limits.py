"""Chat memory and rate limit, on a fake clock."""
from app.ask_service.services.memory import ChatMemory, Turn
from app.ask_service.services.rate_limit import QuestionLimiter
from app.config.ask import MEMORY_MAX_TURNS


class Clock:
    t = 0.0

    def __call__(self):
        return self.t


def test_remembers_within_a_chat_and_keeps_chats_apart():
    m = ChatMemory()
    a, turns, expired = m.open(None)
    assert (turns, expired) == ([], False)
    b, _, _ = m.open(None)
    m.add(a, "q", "ans")
    assert m.open(a) == (a, [Turn("q", "ans")], False)
    assert m.open(b)[1] == []


def test_keeps_only_the_last_turns():
    m = ChatMemory()
    a, _, _ = m.open(None)
    for i in range(MEMORY_MAX_TURNS + 2):
        m.add(a, "q%d" % i, "a")
    turns = m.open(a)[1]
    assert len(turns) == MEMORY_MAX_TURNS and turns[0].question == "q2"


def test_idle_chat_is_forgotten_and_the_caller_is_told():
    clock = Clock()
    m = ChatMemory(ttl_s=10, clock=clock)
    a, _, _ = m.open(None)
    m.add(a, "q", "ans")
    clock.t = 10
    assert m.open(a)[0] == a            # exactly at the limit: kept, and the timer restarts
    clock.t = 20.1
    new, turns, expired = m.open(a)
    assert new != a and turns == [] and expired


def test_unknown_id_gets_a_server_made_one():
    new, _, expired = ChatMemory().open("f" * 32)
    assert new != "f" * 32 and expired


def test_cleared_chat_stays_cleared_if_an_answer_arrives_late():
    m = ChatMemory()
    a, _, _ = m.open(None)
    m.clear(a)
    m.add(a, "q", "late answer")
    assert m.open(a)[2] is True         # expired: it wasn't brought back


def test_least_recently_used_chat_is_dropped_first():
    m = ChatMemory(max_sessions=2)
    a, b = m.open(None)[0], m.open(None)[0]
    m.open(a)                           # a is now the most recently used
    m.open(None)                        # a third chat pushes out b
    assert m.open(a)[0] == a
    assert m.open(b)[2] is True


def test_rate_limit_per_client_and_wait_time():
    clock = Clock()
    lim = QuestionLimiter(limit=2, window_s=60, clock=clock)
    assert lim.hit("x") is None
    clock.t = 10
    assert lim.hit("x") is None
    clock.t = 30
    assert lim.hit("x") == 30           # the first question (t=0) leaves the window at t=60
    assert lim.hit("y") is None         # other clients aren't affected
    clock.t = 60
    assert lim.hit("x") is None
