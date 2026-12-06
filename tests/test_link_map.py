#!/usr/bin/env python3
"""Regression tests for the legacy LINK map validation."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from build_core import validate_link_map

HEADER = b"Warning: No STACK segment\r\n\r\n Start  Stop  Length  Name  Class\r\n"
VALID = HEADER + b" 00000H 005EFH 05F0H CODERES\r\n"

class LinkMapTests(unittest.TestCase):
    def test_valid_map(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "COMMAND.MAP"
            path.write_bytes(VALID)
            validate_link_map(path)

    def test_unresolved_external(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "COMMAND.MAP"
            path.write_bytes(VALID + b"\r\nUnresolved Externals:\r\n\r\nCOPIED_PRE in file(s):\r\n COPY.OBJ(COMMAND)\r\n")
            with self.assertRaisesRegex(RuntimeError, "(?s)Unresolved externals.*COPIED_PRE"):
                validate_link_map(path)

    def test_fixup_overflow(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "IO.MAP"
            path.write_bytes(VALID + b"\r\nFixup offset exceeds field width in FM11IO.OBJ(A) near 012D\r\n")
            with self.assertRaisesRegex(RuntimeError, "Invalid linker fixup.*012D"):
                validate_link_map(path)

    def test_missing_map(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(RuntimeError, "Missing linker map"):
                validate_link_map(Path(directory) / "IO.MAP")

    def test_invalid_map(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "MSDOS.MAP"
            path.write_bytes(b"")
            with self.assertRaisesRegex(RuntimeError, "Missing segment table"):
                validate_link_map(path)

if __name__ == "__main__":
    unittest.main()
