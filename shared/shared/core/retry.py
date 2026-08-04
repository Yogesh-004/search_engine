import logging
import random
from collections.abc import Callable, Sequence
from typing import Any

from tenacity import (
    AsyncRetrying,
    Retrying,
    before_sleep_log,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

DEFAULT_EXCEPTIONS: tuple[type[BaseException], ...] = (Exception,)


def _wait_backoff(base: float) -> Callable[[int], float]:
    def _wait(attempt: int) -> float:
        return base * (2 ** max(0, attempt - 1)) + random.uniform(0, base * 0.25)

    return _wait


def sync_retry(
    attempts: int = 4,
    base: float = 1.5,
    exceptions: Sequence[type[BaseException]] = DEFAULT_EXCEPTIONS,
    logger: logging.Logger = None,
) -> Callable[[Callable], Callable]:
    def decorator(fn: Callable) -> Callable:
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            retryer = Retrying(
                stop=stop_after_attempt(attempts),
                wait=wait_exponential(multiplier=base, max=60),
                retry=retry_if_exception_type(tuple(exceptions)),
                reraise=True,
            )
            if logger:
                retryer = Retrying(
                    stop=stop_after_attempt(attempts),
                    wait=wait_exponential(multiplier=base, max=60),
                    retry=retry_if_exception_type(tuple(exceptions)),
                    before_sleep=before_sleep_log(logger, logging.WARNING),
                    reraise=True,
                )
            for attempt in retryer:
                with attempt:
                    return fn(*args, **kwargs)
            return None

        return wrapper

    return decorator


def async_retry(
    attempts: int = 4,
    base: float = 1.5,
    exceptions: Sequence[type[BaseException]] = DEFAULT_EXCEPTIONS,
    logger: logging.Logger = None,
) -> Callable[[Callable], Callable]:
    def decorator(fn: Callable) -> Callable:
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            retryer = AsyncRetrying(
                stop=stop_after_attempt(attempts),
                wait=wait_exponential(multiplier=base, max=60),
                retry=retry_if_exception_type(tuple(exceptions)),
                reraise=True,
            )
            if logger:
                retryer = AsyncRetrying(
                    stop=stop_after_attempt(attempts),
                    wait=wait_exponential(multiplier=base, max=60),
                    retry=retry_if_exception_type(tuple(exceptions)),
                    before_sleep=before_sleep_log(logger, logging.WARNING),
                    reraise=True,
                )
            async for attempt in retryer:
                with attempt:
                    return await fn(*args, **kwargs)
            return None

        return wrapper

    return decorator
