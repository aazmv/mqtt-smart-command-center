import unittest

from src.storage.command import CommandRecord
from src.storage.database import CommandStore


class CommandStoreTests(unittest.TestCase):
    def test_save_and_get_command_by_request_id(self) -> None:
        store = CommandStore()
        command = CommandRecord(
            request_id="request-1",
            device_id="device-1",
            command_name="turn_on",
            status="created",
        )

        saved = store.save(command)

        self.assertEqual(saved, command)
        self.assertEqual(store.get("request-1"), command)
        self.assertIsNone(store.get("missing"))

    def test_update_status_updates_matching_command(self) -> None:
        store = CommandStore()
        command = CommandRecord(
            request_id="request-1",
            device_id="device-1",
            command_name="turn_on",
            status="created",
        )
        store.save(command)

        updated = store.update_status("request-1", "success")

        self.assertIsNotNone(updated)
        self.assertEqual(updated.status, "success")
        self.assertEqual(store.get("request-1").status, "success")
        self.assertIsNone(store.update_status("missing", "success"))

    def test_list_by_status_returns_only_matching_commands(self) -> None:
        store = CommandStore()
        created = CommandRecord(
            request_id="request-1",
            device_id="device-1",
            command_name="turn_on",
            status="created",
        )
        success = CommandRecord(
            request_id="request-2",
            device_id="device-2",
            command_name="turn_off",
            status="success",
        )
        store.save(created)
        store.save(success)

        self.assertEqual(store.list_by_status("created"), [created])

    def test_increment_retry_count_updates_matching_command(self) -> None:
        store = CommandStore()
        command = CommandRecord(
            request_id="request-1",
            device_id="device-1",
            command_name="turn_on",
            status="created",
        )
        store.save(command)

        first_retry = store.increment_retry_count("request-1")
        second_retry = store.increment_retry_count("request-1")

        self.assertIsNotNone(first_retry)
        self.assertEqual(first_retry.retry_count, 1)
        self.assertIsNotNone(second_retry)
        self.assertEqual(second_retry.retry_count, 2)
        self.assertEqual(store.get("request-1").retry_count, 2)
        self.assertIsNone(store.increment_retry_count("missing"))


if __name__ == "__main__":
    unittest.main()
