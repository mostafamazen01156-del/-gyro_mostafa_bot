import os
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock

# Provide non-secret placeholders for config imports in isolated CI tests.
os.environ.setdefault("BOT_TOKEN", "test-token")
os.environ.setdefault("OPENROUTER_API_KEY", "test-key")

from vip_access import vip_cancel_command


class VipCancellationTests(unittest.IsolatedAsyncioTestCase):
    async def test_cancel_clears_pending_activation(self):
        message = SimpleNamespace(reply_text=AsyncMock())
        context = SimpleNamespace(user_data={"vip_activation_pending": True})
        update = SimpleNamespace(effective_message=message)

        await vip_cancel_command(update, context)

        self.assertNotIn("vip_activation_pending", context.user_data)
        message.reply_text.assert_awaited_once_with("تم إلغاء تفعيل CHECKER VIP.")

    async def test_cancel_without_pending_flow_is_safe(self):
        message = SimpleNamespace(reply_text=AsyncMock())
        context = SimpleNamespace(user_data={})
        update = SimpleNamespace(effective_message=message)

        await vip_cancel_command(update, context)

        message.reply_text.assert_awaited_once_with(
            "مفيش عملية تفعيل VIP شغالة حاليًا."
        )


if __name__ == "__main__":
    unittest.main()
