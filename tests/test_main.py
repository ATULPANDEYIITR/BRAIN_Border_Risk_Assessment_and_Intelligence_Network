import subprocess
import sys
import unittest
from pathlib import Path


class EntryPointTests(unittest.TestCase):
    def test_help_is_available_without_starting_server(self):
        root = Path(__file__).resolve().parents[1]
        result = subprocess.run(
            [sys.executable, str(root / "main.py"), "--help"],
            cwd=root,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--no-demo-data", result.stdout)
        self.assertIn("--db", result.stdout)


if __name__ == "__main__":
    unittest.main()
