from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "hooks" / "lib"))
import ctd_mise_pin as pin  # noqa: E402

TOML = """\
min_version = "2026.1.0"
[settings]
lockfile = true  # not a tool

[tools]
# comment line
"aqua:acme/scanner" = "3.99.0"   # trailing comment with "quotes"
node = ["22.1.0", "20"]
"aqua:acme/pre-commit" = { version = "4.7.0", os = ["unix"] }
java = 'temurin-21.0.2'
multi = [
  "1.0.0",
  "2.0.0",
]

[env]
node = "not-a-pin"
"""


class MisePin(unittest.TestCase):
    def pins(self, parser):
        return parser(TOML)

    def check(self, parser):
        p = parser(TOML)
        self.assertEqual(p["aqua:acme/scanner"], ["3.99.0"])
        self.assertEqual(p["node"], ["22.1.0", "20"])
        self.assertEqual(p["aqua:acme/pre-commit"], ["4.7.0"])
        self.assertEqual(p["java"], ["temurin-21.0.2"])
        self.assertEqual(p["multi"], ["1.0.0", "2.0.0"])
        self.assertNotIn("lockfile", p)

    def test_minimal_parser(self):
        self.check(pin.parse_tools_minimal)

    def test_default_parser(self):
        self.check(pin.tool_pins)

    def test_lookup_exact_and_suffix(self):
        p = pin.tool_pins(TOML)
        self.assertEqual(pin.lookup(p, "scanner"), ["3.99.0"])
        self.assertIsNone(pin.lookup(p, "absent"))
        self.assertIsNone(pin.lookup({"a:x/t": ["1"], "b:y/t": ["2"]}, "t"), "ambiguous suffix")

    def test_main(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "mise.toml"
            f.write_text(TOML, encoding="utf-8")
            self.assertEqual(pin.main(["--file", str(f), "node"]), 0)
            self.assertEqual(pin.main(["--file", str(f), "nothing"]), 1)
            self.assertEqual(pin.main(["--file", str(Path(tmp) / "nope.toml"), "node"]), 2)


if __name__ == "__main__":
    unittest.main()
