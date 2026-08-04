from __future__ import annotations

import logging
import sys
import threading
import time

import httpx
from pythonjsonlogger import jsonlogger


class LokiHandler(logging.Handler):
    def __init__(self, loki_url: str, service: str, flush_interval: float = 5.0):
        super().__init__()
        self.loki_url = loki_url.rstrip("/") + "/loki/api/v1/push"
        self.service = service
        self._buffer: list[dict] = []
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def emit(self, record: logging.LogRecord) -> None:
        try:
            ts = int(record.created * 1_000_000_000)
            entry = {
                "stream": {
                    "service": self.service,
                    "level": record.levelname,
                },
                "values": [[str(ts), self.format(record)]],
            }
            with self._lock:
                self._buffer.append(entry)
        except Exception:
            pass

    def _run(self) -> None:
        while not self._stop.wait(1.0):
            self._flush()

    def _flush(self) -> None:
        with self._lock:
            if not self._buffer:
                return
            batch, self._buffer = self._buffer, []
        try:
            httpx.post(self.loki_url, json={"streams": batch}, timeout=5.0)
        except Exception:
            pass

    def close(self) -> None:
        self._stop.set()
        self._flush()
        super().close()


_loggers: dict[str, logging.Logger] = {}


def setup_logging(service: str, level: str = "INFO", loki_url: str | None = None) -> logging.Logger:
    if service in _loggers:
        return _loggers[service]

    logger = logging.getLogger(service)
    logger.setLevel(getattr(logging, level.upper(), logging.INFO))
    logger.propagate = False

    formatter = jsonlogger.JsonFormatter(
        "%(asctime)s %(levelname)s %(name)s %(message)s %(module)s %(funcName)s %(lineno)d",
        rename_fields={"asctime": "ts"},
    )

    stream = logging.StreamHandler(sys.stdout)
    stream.setFormatter(formatter)
    logger.addHandler(stream)

    if loki_url:
        try:
            logger.addHandler(LokiHandler(loki_url, service))
        except Exception:
            logger.warning("loki handler unavailable", extra={"loki_url": loki_url})

    _loggers[service] = logger
    return logger


def get_logger(name: str = "shared") -> logging.Logger:
    if name in _loggers:
        return _loggers[name]
    return setup_logging(name)


def silence_noisy_loggers() -> None:
    for noisy in ("httpx", "httpcore", "asyncio", "watchfiles"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


def wait_flush(timeout: float = 15.0) -> None:
    deadline = time.time() + timeout
    for handler in logging.getLogger().handlers:
        if isinstance(handler, LokiHandler) and handler._thread.is_alive():
            handler._flush()
    while time.time() < deadline and any(
        isinstance(h, LokiHandler) and h._buffer for h in logging.getLogger().handlers
    ):
        time.sleep(0.2)
