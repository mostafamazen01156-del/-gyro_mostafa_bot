import unittest

from task_router import (
    is_github_repository_request,
    is_image_followup,
    should_open_browser,
)


class TaskRouterTests(unittest.TestCase):
    def test_normal_chat_not_routed_even_with_old_session(self):
        self.assertFalse(should_open_browser("عامل ايه النهارده؟", has_session=True))
        self.assertFalse(should_open_browser("اشرحلي بايثون", has_session=True))

    def test_url_without_action_is_not_browser_task(self):
        self.assertFalse(should_open_browser("https://example.com", has_session=False))
        self.assertFalse(should_open_browser("https://example.com/download", has_session=False))

    def test_explicit_website_action_is_routed(self):
        self.assertTrue(should_open_browser(
            "افتح https://example.com واستخرج النص", has_session=False
        ))

    def test_old_session_needs_site_reference_and_action(self):
        self.assertTrue(should_open_browser("استخرج النص من الصفحة", has_session=True))
        self.assertFalse(should_open_browser("استخرج معنى الكلمة دي", has_session=True))

    def test_github_repo_download_intent(self):
        self.assertTrue(is_github_repository_request(
            "ادخل https://github.com/owner/repo وابعتلي كل الأكواد"
        ))
        self.assertFalse(is_github_repository_request(
            "ايه رأيك في https://github.com/owner/repo"
        ))

    def test_unrelated_text_is_not_image_followup(self):
        self.assertFalse(is_image_followup("اشرحلي درس الجبر"))
        self.assertFalse(is_image_followup("ترجملي الجملة دي"))
        self.assertTrue(is_image_followup("احذف الشخص اللي في الصورة"))


if __name__ == "__main__":
    unittest.main()
