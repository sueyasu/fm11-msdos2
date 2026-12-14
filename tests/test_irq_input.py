#!/usr/bin/env python3
"""Regression checks for IRQ installation after DOSINIT."""
import unittest
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT / "tools"))
from build_core import patch_blocking_input, clean, write_text

class IRQInputTests(unittest.TestCase):
    def test_gateway_and_init(self):
        driver = (ROOT / "fm11/io/driver.asm").read_text()
        self.assertIn("JMP NEAR PTR HWINIT", driver)
        self.assertIn("JMP NEAR PTR WAITDEVICE", driver)
        wait = driver.split("WAITFIFO PROC NEAR", 1)[1].split("WAITFIFO ENDP", 1)[0]
        self.assertIn("STI\n        NOP\n        DB 087H,0DBH,087H,0D2H", wait)
        self.assertLess(wait.index("CMP AL,[IRQTAIL+SI]"), wait.index("DB 087H"))
        self.assertLess(wait.index("DB 087H"), wait.index("WFRETURN:"))
        self.assertNotIn("\n        HLT", wait)
        self.assertIn("PUSHF\n        PUSH AX\n        CLI", wait)
        self.assertIn("WFRETURN:\n        POP AX\n        POPF\n        RET", wait)
        self.assertIn("CMP AL,[IRQTAIL+SI]\n        JNE WFRETURN", wait)
        self.assertIn("MOV WORD PTR ES:[0BH*4],OFFSET LOCALISR", driver)
        self.assertIn("MOV WORD PTR ES:[0CH*4],OFFSET SERIALISR", driver)
        self.assertNotIn("CALL IRQINIT", driver.split("HWINIT:",1)[1])
        reinit = driver.split("RE_INIT PROC FAR",1)[1].split("RE_INIT ENDP",1)[0]
        self.assertIn("PUSH CS\n        POP DS\n        CALL IRQINIT", reinit)
        self.assertIn("PUSHF\n        CLI", reinit)

    def test_local_attention_ack_order(self):
        driver = (ROOT / "fm11/io/driver.asm").read_text()
        isr = driver.split("LOCALISR PROC FAR", 1)[1].split("LOCALISR ENDP", 1)[0]
        self.assertIn("MOV DX,0FD04H\n        IN AL,DX\n        TEST AL,1\n        JZ LIEOI", isr)
        self.assertIn("MOV DX,0FD20H\n        IN AL,DX\n        MOV AH,AL\n        ADD DX,2\n        IN AL,DX\n        MOV BL,AL\n        DEC DX\n        IN AL,DX", isr)
        self.assertIn("MOV BH,AL\n        MOV DX,0FD04H\n        OUT DX,AL\n        MOV AL,20H\n        OUT 0,AL", isr)
        self.assertIn("TEST AH,8\n        JZ LIDONE\n        TEST BH,1\n        JNZ LIDONE", isr)
        self.assertLess(isr.index("OUT 0,AL"), isr.index("CALL FIFOPUT"))
        self.assertIn("CALL FIFOPUT\n        JMP SHORT LIDONE\nLIEOI:\n        MOV AL,20H\n        OUT 0,AL\nLIDONE:", isr)
        self.assertNotIn("MOV AL,63H", isr)
        self.assertNotIn("STI", isr)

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

if __name__ == "__main__":
    unittest.main()
