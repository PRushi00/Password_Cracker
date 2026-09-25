import threading
import time

from core.models import AttemptStatus
from core.scheduler import Scheduler


def test_sequential_stop_on_success():
    seen = []

    def attempt(candidate):
        seen.append(candidate)
        return AttemptStatus.SUCCESS if candidate == "c" else AttemptStatus.FAILURE

    sched = Scheduler(attempt, concurrency=1, stop_on_success=True)
    results = list(sched.run(["a", "b", "c", "d", "e"]))

    assert seen == ["a", "b", "c"]  # stopped after success, d/e never tried
    assert results[-1].status is AttemptStatus.SUCCESS
    assert results[-1].attempt_number == 3
    assert results[-1].reveal_secret() == "c"  # secret attached to success only


def test_sequential_runs_all_without_stop():
    def attempt(candidate):
        return AttemptStatus.FAILURE

    sched = Scheduler(attempt, concurrency=1, stop_on_success=True)
    results = list(sched.run(["a", "b", "c"]))
    assert [r.attempt_number for r in results] == [1, 2, 3]
    assert all(not r.has_secret for r in results)


def test_timeout_classification_from_backend():
    def attempt(candidate):
        return AttemptStatus.TIMEOUT

    sched = Scheduler(attempt, concurrency=1)
    results = list(sched.run(["a"]))
    assert results[0].status is AttemptStatus.TIMEOUT


def test_scheduler_deadline_reclassifies_slow_failure():
    def slow(candidate):
        time.sleep(0.05)
        return AttemptStatus.FAILURE

    sched = Scheduler(slow, concurrency=1, scheduler_deadline=0.01)
    results = list(sched.run(["a"]))
    assert results[0].status is AttemptStatus.TIMEOUT


def test_scheduler_deadline_never_downgrades_success():
    # A slow-but-successful attempt keeps SUCCESS and its credential, and still
    # triggers stop-on-success. (Regression: M2-C #1.)
    def slow_success(candidate):
        time.sleep(0.05)
        return AttemptStatus.SUCCESS

    sched = Scheduler(
        slow_success, concurrency=1, scheduler_deadline=0.01, stop_on_success=True
    )
    results = list(sched.run(["a", "b", "c"]))
    assert len(results) == 1  # stopped on success, not swallowed as TIMEOUT
    assert results[0].status is AttemptStatus.SUCCESS
    assert results[0].reveal_secret() == "a"


def test_lockout_halts_sequentially_even_without_stop_on_success():
    seen = []

    def attempt(candidate):
        seen.append(candidate)
        return AttemptStatus.LOCKED_OUT if candidate == "b" else AttemptStatus.FAILURE

    sched = Scheduler(attempt, concurrency=1, stop_on_success=False)
    results = list(sched.run(["a", "b", "c", "d"]))
    assert seen == ["a", "b"]  # halted at the lockout, c/d never tried
    assert results[-1].status is AttemptStatus.LOCKED_OUT


def test_lockout_halts_concurrently():
    def attempt(candidate):
        time.sleep(0.005)
        return AttemptStatus.LOCKED_OUT if candidate == "3" else AttemptStatus.FAILURE

    sched = Scheduler(attempt, concurrency=2, stop_on_success=False)
    results = list(sched.run([str(i) for i in range(200)]))
    lockouts = [r for r in results if r.status is AttemptStatus.LOCKED_OUT]
    assert len(lockouts) == 1
    assert len(results) < 200  # stopped early


def test_connection_failure_and_leaked_exception():
    def attempt(candidate):
        if candidate == "boom":
            raise RuntimeError("socket exploded")
        return AttemptStatus.CONNECTION_ERROR

    sched = Scheduler(attempt, concurrency=1)
    results = list(sched.run(["x", "boom"]))
    assert results[0].status is AttemptStatus.CONNECTION_ERROR
    # A leaked backend exception is contained, not propagated.
    assert results[1].status is AttemptStatus.CONNECTION_ERROR


def test_concurrency_limit_is_respected():
    lock = threading.Lock()
    state = {"inflight": 0, "max": 0}

    def attempt(candidate):
        with lock:
            state["inflight"] += 1
            state["max"] = max(state["max"], state["inflight"])
        time.sleep(0.02)
        with lock:
            state["inflight"] -= 1
        return AttemptStatus.FAILURE

    sched = Scheduler(attempt, concurrency=3, stop_on_success=False)
    list(sched.run([str(i) for i in range(20)]))
    assert state["max"] <= 3
    assert state["max"] >= 2  # actually parallelized


def test_concurrent_stop_on_success_cancels_pending():
    lock = threading.Lock()
    started = []

    def attempt(candidate):
        with lock:
            started.append(candidate)
        time.sleep(0.01)
        return AttemptStatus.SUCCESS if candidate == "2" else AttemptStatus.FAILURE

    sched = Scheduler(attempt, concurrency=2, stop_on_success=True)
    results = list(sched.run([str(i) for i in range(100)]))

    successes = [r for r in results if r.status is AttemptStatus.SUCCESS]
    assert len(successes) == 1
    # Not all 100 candidates should have started once success was found.
    assert len(started) < 100
