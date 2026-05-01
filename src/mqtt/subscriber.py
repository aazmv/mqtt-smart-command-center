from __future__ import annotations

import json
import logging
from typing import Any

import paho.mqtt.client as mqtt

from src.mqtt.publisher import MqttConfig
from src.storage.database import CommandStore


RESPONSE_TOPIC = "devices/+/responses"
logger = logging.getLogger(__name__)


def parse_response_payload(raw_payload: bytes) -> dict[str, Any] | None:
    try:
        response = json.loads(raw_payload.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        logger.warning("Response ignored; invalid JSON payload (%s)", exc)
        return None

    if not isinstance(response, dict):
        logger.warning("Response ignored; payload must be a JSON object")
        return None

    return response


class MqttResponseSubscriber:
    def __init__(
        self,
        command_store: CommandStore,
        config: MqttConfig | None = None,
    ) -> None:
        self._command_store = command_store
        self._config = config or MqttConfig.from_env()
        self._client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        self._started = False

    def start(self) -> None:
        self._client.on_connect = self._on_connect
        self._client.on_message = self._on_message
        try:
            self._client.connect(self._config.broker_host, self._config.broker_port)
        except OSError as exc:
            self._started = False
            logger.warning(
                "Backend response subscriber not started; "
                "unable to connect to %s:%s (%s)",
                self._config.broker_host,
                self._config.broker_port,
                exc,
            )
            return

        self._client.loop_start()
        self._started = True
        logger.info(
            "Backend response subscriber listening on %s via %s:%s",
            RESPONSE_TOPIC,
            self._config.broker_host,
            self._config.broker_port,
        )

    def stop(self) -> None:
        if not self._started:
            return

        self._client.loop_stop()
        self._client.disconnect()
        self._started = False

    def handle_response(self, response: dict[str, Any]) -> None:
        request_id = response.get("request_id")
        if not isinstance(request_id, str) or not request_id:
            logger.warning("Response ignored; missing or invalid request_id")
            return

        status = response.get("status")
        if status != "success":
            logger.warning("Response ignored; unsupported status=%r", status)
            return

        updated = self._command_store.update_status(request_id, "success")
        if updated is None:
            logger.warning("Response ignored; command not found for request_id=%s", request_id)
            return

        logger.info("Command %s status updated to success", request_id)

    def _on_connect(
        self,
        client: mqtt.Client,
        userdata: Any,
        flags: mqtt.ConnectFlags,
        reason_code: mqtt.ReasonCode,
        properties: mqtt.Properties | None,
    ) -> None:
        client.subscribe(RESPONSE_TOPIC)

    def _on_message(
        self,
        client: mqtt.Client,
        userdata: Any,
        message: mqtt.MQTTMessage,
    ) -> None:
        response = parse_response_payload(message.payload)
        if response is None:
            return

        logger.info("Received response on %s: %s", message.topic, response)
        self.handle_response(response)
