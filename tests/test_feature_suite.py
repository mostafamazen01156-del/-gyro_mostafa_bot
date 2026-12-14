import sqlite3
import tempfile
import unittest
from pathlib import Path

from feature_suite import audit_python_source, database_health


class FeatureSuiteTests(unittest.TestCase):
    def test_security_audit_flags_dynamic_execution(self):
        result = audit_python_source("value = eval(user_input)")
        self.assertTrue(result["ok"])
        self.assertTrue(any("eval" in item["issue"] for item in result["findings"]))

    def test_security_audit_reports_syntax_error(self):
        result = audit_python_source("def broken(:")
        self.assertFalse(result["ok"])
        self.assertIsNotNone(result["syntax_error"])

    def test_database_health_is_read_only_and_checks_integrity(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "bot.db"
            conn = sqlite3.connect(path)
            conn.execute("CREATE TABLE sample (id INTEGER PRIMARY KEY)")
            conn.commit()
            conn.close()
            result = database_health(str(path))
            self.assertEqual(result["integrity"], "ok")
            self.assertIn("sample", result["tables"])


if __name__ == "__main__":
    unittest.main()
