import os
import unittest
from unittest.mock import Mock, patch

# These are test-only placeholders; no production credentials are used.
os.environ.setdefault("BOT_TOKEN", "unit-test-token")
os.environ.setdefault("OPENROUTER_API_KEY", "unit-test-key")

import vip_access


class VipApiValidationTests(unittest.TestCase):
    def test_user_id_validation(self):
        self.assertEqual(vip_access._normalize_vip_user_id("abc-123"), "abc-123")
        self.assertEqual(vip_access._normalize_vip_user_id(123), "123")
        self.assertIsNone(vip_access._normalize_vip_user_id(""))
        self.assertIsNone(vip_access._normalize_vip_user_id(True))
        self.assertIsNone(vip_access._normalize_vip_user_id("bad" + chr(13) + chr(10) + "header"))
        self.assertIsNone(vip_access._normalize_vip_user_id("x" * 129))

    @patch.object(vip_access.requests, "get")
    def test_status_rejects_empty_success_payload(self, get):
        response = Mock(status_code=200)
        response.json.return_value = {}
        get.return_value = response

        state, data = vip_access._check_status("user-1")

        self.assertEqual(state, "invalid")
        self.assertEqual(data, {})

    @patch.object(vip_access.requests, "get")
    def test_status_reports_active_payload(self, get):
        response = Mock(status_code=200)
        response.json.return_value = {"expired": False, "is_banned": False}
        get.return_value = response

        state, data = vip_access._check_status("user-1")

        self.assertEqual(state, "ok")
        self.assertFalse(data["expired"])

    @patch.object(vip_access.requests, "get")
    def test_status_handles_network_error(self, get):
        get.side_effect = vip_access.requests.Timeout("timeout")

        state, data = vip_access._check_status("user-1")

        self.assertEqual(state, "network")
        self.assertEqual(data, {})

    @patch.object(vip_access.requests, "get")
    def test_client_rejects_non_utf8_body(self, get):
        response = Mock(status_code=200, content=bytes([255, 254]))
        get.return_value = response

        state, body = vip_access._fetch_client("user-1")

        self.assertEqual(state, "denied")
        self.assertEqual(body, "")

    @patch.object(vip_access.requests, "get")
    def test_client_accepts_utf8_source_as_data(self, get):
        response = Mock(status_code=200, content=b"print('VIP client')")
        get.return_value = response

        state, body = vip_access._fetch_client("user-1")

        self.assertEqual(state, "ok")
        self.assertEqual(body, "print('VIP client')")


if __name__ == "__main__":
    unittest.main()
