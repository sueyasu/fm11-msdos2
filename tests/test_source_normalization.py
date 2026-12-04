#!/usr/bin/env python3
"""Regression tests for source normalization and the COPY message label."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from build_core import clean

class SourceNormalizationTests(unittest.TestCase):
    def test_high_bit_line_endings(self):
        self.assertEqual(clean(b"A\r\x8aB\r\nC\rD\n"), b"A\nB\nC\nD\n")

    def test_other_high_bit_bytes_preserved(self):
        self.assertEqual(clean(b'DB "\x8a\x80"\r\n'), b'DB "\x8a\x80"\n')

    def test_original_tdata(self):
        raw = (ROOT / "upstream/source/TDATA.ASM").read_bytes()
        self.assertEqual(raw.count(b"\r\x8a"), 4)
        normalized = clean(raw)
        self.assertNotIn(b"\x8a", normalized)
        self.assertRegex(normalized,
                         rb'(?m)^COPIED_POST[ \t]+DB[ \t]+" File\(s\) copied",13,10\nCOPIED_PRE[ \t]+DB[ \t]+"\$"\n')

if __name__ == "__main__":
    unittest.main()
