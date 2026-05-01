from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import Any, Callable

from src.storage.command import CommandRecord


PublishSingle = Callable[..., Any]


class MqttPublishError(RuntimeError):
    pass


@dataclass(frozen=True)
class MqttConfig:
    broker_host: str = "localhost"
    broker_port: int = 1883

    @classmethod
    def from_env(cls) -> "MqttConfig":
        return cls(
            broker_host=os.getenv("MQTT_BROKER_HOST", "localhost"),
            broker_port=int(os.getenv("MQTT_BROKER_PORT", "1883")),
        )


class MqttCommandPublisher:
    def __init__(
        self,
        config: MqttConfig | None = None,
        publish_single: PublishSingle | None = None,
    ) -> None:
        self._config = config or MqttConfig.from_env()
        self._publish_single = publish_single

    def publish_command(self, command: CommandRecord) -> None:
        topic = f"devices/{command.device_id}/commands"
        payload = json.dumps(
            {
                "request_id": command.request_id,
                "command_name": command.command_name,
            }
        )
        self._publish(topic, payload)

    def _publish(self, topic: str, payload: str) -> None:
        publish_single = self._publish_single
        if publish_single is None:
            from paho.mqtt import publish

            publish_single = publish.single

        try:
            publish_single(
                topic,
                payload=payload,
                hostname=self._config.broker_host,
                port=self._config.broker_port,
            )
        except OSError as exc:
            raise MqttPublishError("MQTT publish failed") from exc
