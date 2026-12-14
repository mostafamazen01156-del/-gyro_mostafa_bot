import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from dev_lab import inspect_python_source
from file_center import inspect_file
from task_orchestrator import detect_task


class AddedToolsTests(unittest.TestCase):
    def test_dispatch_only_explicit_intents(self):
        self.assertIsNone(detect_task("عامل ايه يا صاحبي"))
        self.assertIsNone(detect_task("افتحلي موضوع البرمجة"))
        self.assertEqual(detect_task("/health")["kind"], "health")
        self.assertEqual(detect_task("/pycheck print(1)")["query"], "print(1)")
        self.assertEqual(detect_task("ابحث عن Python 3.13")["kind"], "search")

    def test_python_source_check_does_not_execute(self):
        result = inspect_python_source("print('safe')\n")
        self.assertTrue(result["ok"])
        broken = inspect_python_source("def broken(:\n")
        self.assertFalse(broken["ok"])
        self.assertIn("SyntaxError", broken["message"])

    def test_text_and_json_file_inspection(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.json"
            path.write_text(json.dumps({"name": "MOSTAFA"}), encoding="utf-8")
            result = inspect_file(path)
            self.assertEqual(result["kind"], "text")
            self.assertIn("MOSTAFA", result["text"])

    def test_zip_listing(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.zip"
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("src/main.py", "print('ok')")
            result = inspect_file(path)
            self.assertEqual(result["kind"], "archive")
            self.assertIn("src/main.py", result["text"])

    def test_file_size_limit(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "large.txt"
            with path.open("wb") as handle:
                handle.truncate(20 * 1024 * 1024 + 1)
            with self.assertRaises(ValueError):
                inspect_file(path)


if __name__ == "__main__":
    unittest.main()
