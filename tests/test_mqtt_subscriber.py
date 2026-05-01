import unittest

from src.mqtt.subscriber import MqttResponseSubscriber, parse_response_payload
from src.storage.command import CommandRecord
from src.storage.database import CommandStore


class MqttResponseSubscriberTests(unittest.TestCase):
    def test_parse_response_payload_ignores_invalid_payloads(self) -> None:
        self.assertIsNone(parse_response_payload(b"{bad"))
        self.assertIsNone(parse_response_payload(b"[]"))

    def test_handle_response_ignores_malformed_or_unsupported_messages(self) -> None:
        store = CommandStore()
        command = CommandRecord(
            request_id="request-1",
            device_id="device-1",
            command_name="turn_on",
            status="created",
        )
        store.save(command)
        subscriber = MqttResponseSubscriber(store)

        subscriber.handle_response({})
        subscriber.handle_response({"request_id": "", "status": "success"})
        subscriber.handle_response({"request_id": ["request-1"], "status": "success"})
        subscriber.handle_response({"request_id": "request-1", "status": "failed"})
        subscriber.handle_response({"request_id": "missing", "status": "success"})

        self.assertEqual(store.get("request-1").status, "created")

    def test_handle_response_updates_matching_command_to_success(self) -> None:
        store = CommandStore()
        command = CommandRecord(
            request_id="request-1",
            device_id="device-1",
            command_name="turn_on",
            status="created",
        )
        store.save(command)
        subscriber = MqttResponseSubscriber(store)

        subscriber.handle_response({"request_id": "request-1", "status": "success"})

        self.assertEqual(store.get("request-1").status, "success")


if __name__ == "__main__":
    unittest.main()
