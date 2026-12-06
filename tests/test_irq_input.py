#!/usr/bin/env python3
"""Regression checks for IRQ installation after DOSINIT."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class IRQInputTests(unittest.TestCase):
    def test_gateway_and_init(self):
        driver = (ROOT / "fm11/io/driver.asm").read_text()
        self.assertIn("JMP NEAR PTR HWINIT", driver)
        self.assertIn("JMP NEAR PTR WAITDEVICE", driver)
        self.assertIn("STI\n        HLT", driver)
        self.assertIn("MOV WORD PTR ES:[0BH*4],OFFSET LOCALISR", driver)
        self.assertIn("MOV WORD PTR ES:[0CH*4],OFFSET SERIALISR", driver)
        self.assertNotIn("CALL IRQINIT", driver.split("HWINIT:",1)[1])
        reinit = driver.split("RE_INIT PROC FAR",1)[1].split("RE_INIT ENDP",1)[0]
        self.assertIn("PUSH CS\n        POP DS\n        CALL IRQINIT", reinit)
        self.assertIn("PUSHF\n        CLI", reinit)

    def test_kernel_unmodified_by_irq_stage(self):
        core = (ROOT / "tools/build_core.py").read_text()
        self.assertNotIn("patch_blocking_input", core)
        self.assertNotIn("FM11_WAIT_INPUT", core)

if __name__ == "__main__":
    unittest.main()
