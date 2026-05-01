from __future__ import annotations

import argparse
import json
import logging
from typing import Any

import paho.mqtt.client as mqtt

from src.mqtt.publisher import MqttConfig


logger = logging.getLogger(__name__)


def command_topic(device_id: str) -> str:
    return f"devices/{device_id}/commands"


def response_topic(device_id: str) -> str:
    return f"devices/{device_id}/responses"


def build_success_response(command_payload: dict[str, Any]) -> str:
    return json.dumps(
        {
            "request_id": command_payload["request_id"],
            "status": "success",
        }
    )


def parse_command_payload(raw_payload: bytes) -> dict[str, Any] | None:
    try:
        command = json.loads(raw_payload.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        logger.warning("Command ignored; invalid JSON payload (%s)", exc)
        return None

    if not isinstance(command, dict):
        logger.warning("Command ignored; payload must be a JSON object")
        return None

    request_id = command.get("request_id")
    if not isinstance(request_id, str) or not request_id:
        logger.warning("Command ignored; missing or invalid request_id")
        return None

    return command


class DeviceSimulator:
    def __init__(self, device_id: str, config: MqttConfig | None = None) -> None:
        self._device_id = device_id
        self._config = config or MqttConfig.from_env()
        self._client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)

    def run(self) -> None:
        self._client.on_connect = self._on_connect
        self._client.on_message = self._on_message
        self._client.connect(self._config.broker_host, self._config.broker_port)
        logger.info(
            "Device simulator listening on %s via %s:%s",
            command_topic(self._device_id),
            self._config.broker_host,
            self._config.broker_port,
        )
        self._client.loop_forever()

    def _on_connect(
        self,
        client: mqtt.Client,
        userdata: Any,
        flags: mqtt.ConnectFlags,
        reason_code: mqtt.ReasonCode,
        properties: mqtt.Properties | None,
    ) -> None:
        client.subscribe(command_topic(self._device_id))

    def _on_message(
        self,
        client: mqtt.Client,
        userdata: Any,
        message: mqtt.MQTTMessage,
    ) -> None:
        payload = parse_command_payload(message.payload)
        if payload is None:
            return

        logger.info("Received command on %s: %s", message.topic, payload)
        client.publish(
            response_topic(self._device_id),
            payload=build_success_response(payload),
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Run a minimal MQTT device simulator.")
    parser.add_argument("device_id")
    args = parser.parse_args()

    DeviceSimulator(device_id=args.device_id).run()


if __name__ == "__main__":
    main()
