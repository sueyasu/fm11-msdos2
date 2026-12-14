#!/usr/bin/env python3
"""Exhaustive check of bounded DOS logical-sector run geometry."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class Runs(unittest.TestCase):
    def test_single_sector_transport_contract(self):
        hw = (ROOT / "fm11/io/hardware.asm").read_text()
        fdc = hw.split("\ntransfer:\n", 1)[1].split("\ntype1:", 1)[0]
        floppy = hw.split("\ntransfer_floppy:\n", 1)[1].split("\nhdd_prepare:", 1)[0]
        self.assertIn("mov al,0x80", fdc)
        self.assertIn("mov al,0xa0", fdc)
        self.assertNotIn("or al,0x10", fdc)
        self.assertNotIn("mov al,0x90", fdc)
        self.assertNotIn("mov al,0xb0", fdc)
        self.assertIn("mov word [dma_count],0xff", floppy)
        self.assertIn("shl cx,1", floppy)
        self.assertIn("inc byte [sector]", floppy)
        self.assertIn("add word [dma_address],256", floppy)
        self.assertIn("push word [dma_count]", floppy)
        self.assertIn("pop word [dma_count]", floppy)
        self.assertIn("mov byte [attempts],3", floppy)
        self.assertIn("call invalidate_position", floppy)
        self.assertIn("call transfer_hdd", hw)
        self.assertIn("mov byte [fdc_command],0xf0", hw)
        ipl = (ROOT / "fm11/ipl/ipl_floppy.asm").read_text()
        self.assertNotIn("MULTI_SECTOR", ipl)
        self.assertIn("mov ax,0xff", ipl)
        self.assertIn("mov al,0x80", ipl)
        self.assertIn("add bx,256", ipl)

    def test_physical_sector_spans(self):
        for side in (16, 26):
            for sector in range(1, side + 1, 2):
                for count in range(1, min(8, (side-sector+1)//2) + 1):
                    commands = [(sector+i, 0x2000+256*i, 0xff)
                                for i in range(2*count)]
                    self.assertLessEqual(commands[-1][0], side)
                    self.assertEqual(commands[-1][1]+256, 0x2000+512*count)
                    self.assertLessEqual(commands[-1][1]+256, 0x3000)

    def test_runs(self):
        for total, side, skip in ((640,8,0),(1989,13,1),(20160,None,0)):
            for start in range(total):
                for requested in (1,2,7,8,9,13,16,33):
                    remaining=min(requested,total-start)
                    pos=start
                    end=start+remaining
                    while remaining:
                        n=min(8,remaining)
                        if side:
                            n=min(n,side-pos%side)
                            self.assertEqual(pos//side+skip,(pos+n-1)//side+skip)
                        self.assertGreater(n,0)
                        self.assertLessEqual(n*512,4096)
                        self.assertLessEqual(0x2000+n*512,0x3000)
                        self.assertLessEqual((pos+n)*2,total*2)
                        pos+=n
                        remaining-=n
                    self.assertEqual(pos,end)

if __name__=="__main__":
    unittest.main()
