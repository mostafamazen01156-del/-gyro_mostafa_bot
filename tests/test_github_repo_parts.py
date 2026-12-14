import os
import tempfile
import unittest

import github_repo


class GitHubArchivePartsTests(unittest.TestCase):
    def test_split_archive_without_total_size_limit(self):
        with tempfile.TemporaryDirectory() as directory:
            source = os.path.join(directory, "repo.zip")
            original = b"abcdef0123456789"
            with open(source, "wb") as output:
                output.write(original)

            previous_limit = github_repo.TELEGRAM_SAFE_PART_BYTES
            try:
                github_repo.TELEGRAM_SAFE_PART_BYTES = 5
                parts = github_repo.split_archive_for_telegram(source, directory)
            finally:
                github_repo.TELEGRAM_SAFE_PART_BYTES = previous_limit

            self.assertEqual(len(parts), 4)
            chunks = []
            for path in parts:
                with open(path, "rb") as part:
                    chunks.append(part.read())
            rebuilt = b"".join(chunks)
            self.assertEqual(rebuilt, original)


if __name__ == "__main__":
    unittest.main()
