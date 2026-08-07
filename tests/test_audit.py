from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

from pubassure.audit import scan_tree


class AuditTests(unittest.TestCase):
    def test_finds_personal_path_and_email(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            unsafe_path = "/" + "Users/" + "example/private.txt"
            unsafe_email = "person" + "@" + "example.net"
            (root / "unsafe.md").write_text(
                f"Local file: {unsafe_path}\nContact: {unsafe_email}\n",
                encoding="utf-8",
            )
            rules = {finding.rule for finding in scan_tree(root)}
            self.assertEqual(rules, {"absolute-macos-home", "email-address"})


if __name__ == "__main__":
    unittest.main()
