from __future__ import annotations

from dataclasses import replace
from threading import Lock

from src.storage.command import CommandRecord, utc_now


class CommandStore:
    def __init__(self) -> None:
        self._commands: dict[str, CommandRecord] = {}
        self._lock = Lock()

    def save(self, command: CommandRecord) -> CommandRecord:
        with self._lock:
            self._commands[command.request_id] = command
            return command

    def get(self, request_id: str) -> CommandRecord | None:
        with self._lock:
            return self._commands.get(request_id)

    def list_by_status(self, status: str) -> list[CommandRecord]:
        with self._lock:
            return [command for command in self._commands.values() if command.status == status]

    def update_status(self, request_id: str, status: str) -> CommandRecord | None:
        with self._lock:
            command = self._commands.get(request_id)
            if command is None:
                return None

            updated = replace(command, status=status, updated_at=utc_now())
            self._commands[request_id] = updated
            return updated

    def increment_retry_count(self, request_id: str) -> CommandRecord | None:
        with self._lock:
            command = self._commands.get(request_id)
            if command is None:
                return None

            updated = replace(
                command,
                retry_count=command.retry_count + 1,
                updated_at=utc_now(),
            )
            self._commands[request_id] = updated
            return updated
