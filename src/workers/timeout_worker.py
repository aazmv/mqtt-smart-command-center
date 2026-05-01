from __future__ import annotations

import logging
from datetime import timedelta
from threading import Event, Thread

from src.mqtt.publisher import MqttCommandPublisher, MqttPublishError
from src.storage.command import CommandRecord, utc_now
from src.storage.database import CommandStore


CHECK_INTERVAL_SECONDS = 5
COMMAND_TIMEOUT_SECONDS = 10
MAX_RETRIES = 3
CREATED_STATUS = "created"
FAILED_STATUS = "failed"
logger = logging.getLogger(__name__)


class TimeoutRetryWorker:
    def __init__(
        self,
        command_store: CommandStore,
        command_publisher: MqttCommandPublisher,
    ) -> None:
        self._command_store = command_store
        self._command_publisher = command_publisher
        self._stop_event = Event()
        self._thread: Thread | None = None

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return

        self._stop_event.clear()
        self._thread = Thread(target=self.run_loop, name="timeout-retry-worker", daemon=True)
        self._thread.start()
        logger.info("Timeout retry worker started")

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=1)
        logger.info("Timeout retry worker stopped")

    def run_loop(self) -> None:
        while not self._stop_event.is_set():
            self.run_once()
            self._stop_event.wait(CHECK_INTERVAL_SECONDS)

    def run_once(self) -> None:
        for command in self._command_store.list_by_status(CREATED_STATUS):
            if not self._is_timed_out(command):
                continue

            if command.retry_count >= MAX_RETRIES:
                failed = self._command_store.update_status(command.request_id, FAILED_STATUS)
                if failed is not None:
                    logger.info("Command %s marked as failed", command.request_id)
                continue

            try:
                self._command_publisher.publish_command(command)
                logger.info("Command %s republished", command.request_id)
            except MqttPublishError:
                logger.warning("Command %s republish failed", command.request_id)
            finally:
                retried = self._command_store.increment_retry_count(command.request_id)
                if retried is not None:
                    logger.info(
                        "Command %s retry_count incremented to %s",
                        command.request_id,
                        retried.retry_count,
                    )

    def _is_timed_out(self, command: CommandRecord) -> bool:
        timeout_threshold = utc_now() - timedelta(seconds=COMMAND_TIMEOUT_SECONDS)
        return command.updated_at <= timeout_threshold
