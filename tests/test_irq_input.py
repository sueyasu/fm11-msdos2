#!/usr/bin/env python3
"""Check the blocking wait patch and fixed OEM gateway contract."""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from build_core import patch_blocking_input, clean, write_text

class IRQInputTests(unittest.TestCase):
    def test_patch(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            for name in ("MISC.ASM", "CTRLC.ASM"):
                write_text(work / name, clean((ROOT / "upstream/source" / name).read_bytes()))
            write_text(work / "IO.ASM", b"auxin1:\tcall\tSPOOLINT\nauxin2:\tmov\tah, 1\nconin1:\tcall\tSTATCHK\t;Wait for input ready\n\tjz\tconin1\n")
            write_text(work / "STDIO.ASM", b"INCLUDE IO2.ASM\nCODE ENDS\nEND\n")
            patch_blocking_input(work)
            io = (work / "IO.ASM").read_text()
            self.assertIn("jnz FM11_CON_READY\n        call FM11_WAIT_INPUT\n        jmp conin1", io)
            self.assertIn("auxin1: call SPOOLINT\n        call FM11_WAIT_INPUT", io)
            stdio = (work / "STDIO.ASM").read_text()
            self.assertIn("LDS SI,DWORD PTR [SI.fcb_FIRCLUS]", stdio)
            self.assertIn("DW 0003H,0400H", stdio)
            self.assertIn("invoke FM11_WAIT_INPUT", (work / "MISC.ASM").read_text())
            self.assertIn("invoke FM11_WAIT_INPUT", (work / "CTRLC.ASM").read_text())

    def test_gateway(self):
        driver = (ROOT / "fm11/io/driver.asm").read_text()
        self.assertIn("JMP NEAR PTR HWINIT", driver)
        self.assertIn("JMP NEAR PTR WAITDEVICE", driver)
        self.assertIn("STI\n        HLT", driver)
        self.assertIn("MOV WORD PTR ES:[0BH*4],OFFSET LOCALISR", driver)
        self.assertIn("MOV WORD PTR ES:[0CH*4],OFFSET SERIALISR", driver)

if __name__ == "__main__":
    unittest.main()
