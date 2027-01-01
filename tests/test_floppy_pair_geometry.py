#!/usr/bin/env python3
"""Check the physical mapping contract for every DOS logical sector."""
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

class PairGeometry(unittest.TestCase):
    def test_all_pairs(self):
        for logical, spt, skip, cylinders in ((640,16,0,40),):
            for lba in range(logical):
                a,b=2*lba,2*lba+1
                ta,ra=divmod(a,spt)
                tb,rb=divmod(b,spt)
                ta+=skip
                tb+=skip
                self.assertEqual(ta,tb)
                self.assertEqual(rb,ra+1)
                self.assertLess(ta,2*cylinders)
                self.assertLess(rb,spt)
    def test_native_hd(self):
        for lba in range(2464):
            physical, half = divmod(lba,2)
            track, sector = divmod(physical,8)
            self.assertLess(track,154)
            self.assertLess(sector,8)
            self.assertEqual((track*8+sector)*1024+half*512,lba*512)
        self.assertEqual(divmod(1231,8),(153,7))

    def test_hd_deblocking_contract(self):
        drv=(ROOT/"fm11/io/driver.asm").read_text()
        hw=(ROOT/"fm11/io/hardware.asm").read_text()
        routine=drv.split("HDVOLIO PROC NEAR",1)[1].split("HDVOLIO ENDP",1)[0]
        self.assertIn("TEST SI,1",routine)
        self.assertIn("ADD DI,1024",routine)
        self.assertIn("AND AX,0FFFEH",routine)
        self.assertIn("MOV DI,3000H",routine)
        self.assertIn("MOV CX,256",routine)
        self.assertIn("REP MOVSW",routine)
        self.assertIn("JNC HDV_READ_OK",routine)
        self.assertLess(routine.index("CALL DWORD PTR CS:[HWREADRUN]"),
                        routine.index("CALL DWORD PTR CS:[HWWRITERUN]"))
        self.assertIn("mov word [dma_count],0x3ff",hw)
        self.assertIn("cmp ax,1232",hw)
        self.assertIn("mov cx,8",hw)

if __name__=="__main__":
    unittest.main()

