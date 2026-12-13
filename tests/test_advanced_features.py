import unittest

from agent_orchestrator import should_use_multi_agent
from media_processing import extract_document_text
from sandbox_runner import ALLOWED_LANGUAGES


class AdvancedFeatureTests(unittest.TestCase):
    def test_multi_agent_only_for_complex_profiles(self):
        self.assertFalse(should_use_multi_agent("general", "x" * 300))
        self.assertTrue(should_use_multi_agent("coding", "x" * 200))
        self.assertFalse(should_use_multi_agent("coding", "print(1)"))

    def test_multi_agent_can_be_disabled(self):
        self.assertFalse(should_use_multi_agent("security", "راجع ثغرات التطبيق", False))

    def test_text_document_extraction(self):
        self.assertEqual(extract_document_text("note.txt", b"hello"), "hello")

    def test_unsupported_document_type(self):
        with self.assertRaises(ValueError):
            extract_document_text("archive.zip", b"data")

    def test_sandbox_language_allowlist(self):
        self.assertIn("python", ALLOWED_LANGUAGES)
        self.assertNotIn("powershell", ALLOWED_LANGUAGES)


if __name__ == "__main__":
    unittest.main()
