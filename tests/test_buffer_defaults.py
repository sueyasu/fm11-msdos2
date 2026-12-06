#!/usr/bin/env python3
"""Guard the OEM/SYSINIT buffer configuration contract."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class BufferDefaults(unittest.TestCase):
    def test_oem_defaults_before_sysinit(self):
        driver = (ROOT / "fm11/io/driver.asm").read_text()
        self.assertIn("EXTRN BUFFERS:BYTE", driver)
        self.assertRegex(driver, r"MOV WORD PTR \[MEMORY_SIZE\],BX\s+IF JAPANESE[\s\S]*?ENDIF\s+(?:;[^\n]*\n\s*)*MOV AL,8\s+CMP BX,4000H\s+JB CACHEDEFAULT\s+MOV AL,16\s+CACHEDEFAULT:\s+MOV BYTE PTR \[BUFFERS\],AL")
        self.assertLess(driver.index("MOV BYTE PTR [BUFFERS],AL"), driver.index("JMP SYSINIT"))

    def test_upstream_override_and_allocation(self):
        source = (ROOT / "upstream/source/SYSINIT.ASM").read_text(encoding="latin1")
        self.assertRegex(source, r"PUBLIC\s+BUFFERS")
        self.assertRegex(source, r"BUFFERS\s+DB\s+2")
        self.assertRegex(source, r"CMP\s+AX,100[^\n]*\n\s*JAE\s+badop[^\n]*\n\s*MOV\s+\[BUFFERS\],AL")
        self.assertRegex(source, r"DEC\s+\[BUFFERS\]")

if __name__ == "__main__":
    unittest.main()
