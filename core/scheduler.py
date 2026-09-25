"""Attempt scheduler.

Drives candidates through an ``attempt_fn`` and yields classified
:class:`AttemptResult` objects. The scheduler is deliberately protocol-blind:
``attempt_fn`` is any callable mapping a candidate string to an
:class:`AttemptStatus`. The controller wires a backend into it; tests pass a
stub.

Concurrency
-----------
* ``concurrency == 1``  -> strictly sequential; submission order equals
  completion order, so attempt numbering is exact.
* ``concurrency  > 1``  -> up to N candidates are in flight at once. Ordering
  is therefore *not* guaranteed, and stop-on-success needs real cancellation
  semantics, handled below.

Stop-on-success under concurrency
----------------------------------
When a SUCCESS is observed we:
  1. stop pulling new candidates from the stream, and
  2. cancel every future that has not started yet.

Attempts already running cannot be force-killed safely from another thread, so
they are allowed to finish, but their results are discarded once a success is
confirmed. This is an intentional, tested property rather than a pretense that
concurrent execution behaves exactly like sequential execution.
"""

from __future__ import annotations

import time
from concurrent.futures import (
    FIRST_COMPLETED,
    CancelledError,
    Future,
    ThreadPoolExecutor,
    wait,
)
from typing import Callable, Iterable, Iterator, Optional

from core.models import AttemptResult, AttemptStatus

AttemptFn = Callable[[str], AttemptStatus]


class Scheduler:
    def __init__(
        self,
        attempt_fn: AttemptFn,
        *,
        concurrency: int = 1,
        stop_on_success: bool = True,
        scheduler_deadline: Optional[float] = None,
    ) -> None:
        if concurrency < 1:
            raise ValueError("concurrency must be >= 1")
        self._attempt_fn = attempt_fn
        self._concurrency = concurrency
        self._stop_on_success = stop_on_success
        # A wall-clock budget for the whole attempt, distinct from the backend's
        # connection/authentication socket timeouts. It only ever *reclassifies
        # a non-success result* as TIMEOUT — a SUCCESS is never downgraded.
        self._scheduler_deadline = scheduler_deadline

    def _should_stop(self, result: AttemptResult) -> bool:
        """Whether the run halts after ``result``.

        Success halts when configured; a lockout ALWAYS halts, regardless of
        ``stop_on_success`` — continuing past a detected lockout is both useless
        and harmful (operational-safety).
        """
        if result.status.is_lockout:
            return True
        return result.status.is_success and self._stop_on_success

    def run(self, candidates: Iterable[str]) -> Iterator[AttemptResult]:
        if self._concurrency == 1:
            yield from self._run_sequential(candidates)
        else:
            yield from self._run_concurrent(candidates)

    # -- sequential ---------------------------------------------------------

    def _run_sequential(
        self, candidates: Iterable[str]
    ) -> Iterator[AttemptResult]:
        attempt_number = 0
        for candidate in candidates:
            attempt_number += 1
            result = self._attempt(attempt_number, candidate)
            yield result
            if self._should_stop(result):
                return

    # -- concurrent ---------------------------------------------------------

    def _run_concurrent(
        self, candidates: Iterable[str]
    ) -> Iterator[AttemptResult]:
        it = iter(candidates)
        attempt_number = 0
        stopped = False
        pending: dict[Future, tuple[int, str]] = {}

        with ThreadPoolExecutor(max_workers=self._concurrency) as pool:

            def fill() -> None:
                """Top up the in-flight window from the stream."""
                nonlocal attempt_number
                while not stopped and len(pending) < self._concurrency:
                    try:
                        candidate = next(it)
                    except StopIteration:
                        return
                    attempt_number += 1
                    fut = pool.submit(
                        self._attempt, attempt_number, candidate
                    )
                    pending[fut] = (attempt_number, candidate)

            fill()
            while pending:
                done, _ = wait(pending, return_when=FIRST_COMPLETED)
                for fut in done:
                    pending.pop(fut, None)
                    # A cancelled future has no result; skip it rather than
                    # letting fut.result() raise CancelledError and crash.
                    if fut.cancelled():
                        continue
                    try:
                        result = fut.result()
                    except CancelledError:
                        continue
                    if stopped:
                        # A stop was already triggered; discard late results
                        # from attempts that were mid-flight.
                        continue
                    yield result
                    if self._should_stop(result):
                        stopped = True
                        # Cancel everything not yet started.
                        for other in list(pending):
                            other.cancel()
                if not stopped:
                    fill()

    # -- single attempt -----------------------------------------------------

    def _attempt(self, attempt_number: int, candidate: str) -> AttemptResult:
        start = time.perf_counter()
        try:
            status = self._attempt_fn(candidate)
        except Exception:
            # A backend that leaks an exception is treated as a connection
            # error rather than crashing the whole run.
            status = AttemptStatus.CONNECTION_ERROR
        elapsed = time.perf_counter() - start

        # A confirmed SUCCESS is never downgraded. Report it before the
        # deadline check so a slow-but-successful attempt keeps its credential
        # and still triggers stop-on-success.
        if status.is_success:
            return AttemptResult.success(attempt_number, elapsed, candidate)

        if (
            self._scheduler_deadline is not None
            and elapsed > self._scheduler_deadline
        ):
            # Diagnostic wall-clock guard, separate from the backend's
            # connection/authentication socket timeouts.
            status = AttemptStatus.TIMEOUT

        return AttemptResult(attempt_number, status, elapsed)
