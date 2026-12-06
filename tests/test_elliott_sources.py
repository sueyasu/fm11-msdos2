#!/usr/bin/env python3
"""Check the direct reconstruction and the generated FM-11 module layout."""
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from build_core import (check_elliott, prepare_reconstructed_io,
                        patch_blocking_input, clean, write_text, ELLIOTT)

class ElliottSources(unittest.TestCase):
    def test_originals(self):
        check_elliott()

    def test_generated_module(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            for name in ("STDIO.ASM", "MISC.ASM", "CTRLC.ASM"):
                write_text(work / name, clean((ROOT / "upstream/source" / name).read_bytes()))
            prepare_reconstructed_io(work)
            io = (work / "IO.ASM").read_text()
            self.assertNotRegex(io, r"(?im)^\s*CODE\s+(SEGMENT|ENDS)\b")
            self.assertNotRegex(io, r"(?im)^\s*END\s*$")
            self.assertNotRegex(io, r"(?im)^\s*INCLUDE\s+(STRIN|IO2)\.ASM")
            self.assertNotIn("FunctionKeys", io)
            self.assertEqual((work / "IO2.ASM").read_bytes().replace(b"\r\n", b"\n"),
                             clean((ELLIOTT / "IO2.ASM").read_bytes()))
            patch_blocking_input(work)
            stdio = (work / "STDIO.ASM").read_text()
            self.assertIn("INCLUDE IO.ASM\nINCLUDE STRIN.ASM\nINCLUDE IO2.ASM", stdio)
            self.assertLess(stdio.index("FM11_WAIT_INPUT PROC"), stdio.index("CODE ENDS"))
            self.assertIn("call FM11_WAIT_INPUT", (work / "IO.ASM").read_text())
            # The official DOSMES module already contains the generic
            # escape-key table and dispatcher used by official STRIN.
            dosmes = (ROOT / "upstream/source/DOSMES.ASM").read_bytes()
            strin = (ROOT / "upstream/source/STRIN.ASM").read_bytes()
            self.assertRegex(dosmes, rb"(?i)PUBLIC\s+OEMFunctionKey")
            self.assertRegex(strin, rb"(?i)transfer\s+OEMFunctionKey")

if __name__ == "__main__":
    unittest.main()
