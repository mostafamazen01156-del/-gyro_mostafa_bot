import unittest
from unittest.mock import patch

from code_runner import RunnerError, _extract_source, _runner_base_url


class CodeRunnerTests(unittest.TestCase):
    def test_extract_python(self):
        language, source = _extract_source("/run python print('hello')")
        self.assertEqual(language, "python")
        self.assertEqual(source, "print('hello')")

    def test_reject_unsupported_language(self):
        with self.assertRaises(RunnerError):
            _extract_source("/run ruby puts 1")

    def test_reject_oversized_source(self):
        with self.assertRaises(RunnerError):
            _extract_source("/run python " + ("x" * 33000))

    def test_runner_url_required(self):
        with patch.dict("os.environ", {}, clear=True):
            with self.assertRaises(RunnerError):
                _runner_base_url()


if __name__ == "__main__":
    unittest.main()
