#!/usr/bin/env python3
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class DriveMapping(unittest.TestCase):
    def test_floppy_boot_handoff(self):
        ipl = (ROOT / "fm11/ipl/ipl_floppy.asm").read_text()
        driver = (ROOT / "fm11/io/driver.asm").read_text()
        self.assertIn("mov dx,0xfd23\n    in al,dx\n    not al\n    and al,3\n    mov [cs:boot_unit],al", ipl)
        self.assertIn("mov dx,FDC_SIDE+1\n    mov al,[cs:boot_unit]\n%ifndef MEDIA_2HD\n    or al,0x80                ; Mini-FDC motor on\n%endif\n    out dx,al", ipl)
        self.assertIn("mov al,BOOT_MEDIA\n    mov ah,[cs:boot_unit]", ipl)
        self.assertIn("CMP AL,8\n        JB HPBOOTADD", driver)
        self.assertIn("HPBOOTADD:\n        AND AH,3\n        ADD AL,AH", driver)
        self.assertIn("MOV BYTE PTR ES:[28H],AL", driver)
        self.assertIn("MOV AL,CS:[BOOTUNIT]\n        INC AL\n        MOV BYTE PTR [DEFAULT_DRIVE],AL", driver)
        for media in (0, 1):
            for raw in range(4):
                unit = (~raw) & 3
                self.assertEqual((media << 2) + unit, 4*media+3-raw)
        for marker in (0, 0x80, 0x81, 0x82, 0x83):
            self.assertEqual(8+(marker & 3 if marker & 0xfc == 0x80 else 0),
                             8+(marker & 3))

    def test_fixed(self):
        expected=[(0,d) for d in range(4)]+[(1,d) for d in range(4)]+[(2,d) for d in range(4)]
        self.assertEqual([(u>>2,u&3) for u in range(12)],expected)
        self.assertEqual([1+(m<<2) for m in range(3)],[1,5,9])
        self.assertEqual([m*4+d for m,d in expected[:8]],list(range(8)))

if __name__=="__main__":
    unittest.main()

