import unittest
from tools.release import scan


class Audit(unittest.TestCase):
    def test_reject_accidental_publication(self):
        for raw in (b"\0", b"x" * 300001, b"user" + b"@example.test",
                    b"ghp_" + b"x" * 32, b"/" + b"Users" + b"/example/f",
                    b"https:" + b"//example.test", b"https:" + b"//github.com/private/project",
                    b"https:" + b"//github.com/github/spec-kit/../other",
                    b"import " + b"unreviewed_package"):
            with self.subTest(raw=raw[:10]), self.assertRaises(ValueError):
                scan("example.py", raw)

    def test_public_documentation_and_standard_library(self):
        scan("example.py", b"from pathlib import Path")
        scan("example.md", b"https://agentskills.io/specification")
