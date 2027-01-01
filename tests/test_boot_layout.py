#!/usr/bin/env python3
import struct
import sys
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))
from boot_layout import *
from build_io import relocate

class Layout(unittest.TestCase):
    def test_layout(self):
        self.assertEqual((DRIVER_LIMIT,HARDWARE_LIMIT,IO_SIZE,RESERVED,LOAD_END),
                         (14848,2560,17408,73,0xd000))
        driver=(ROOT/"fm11/io/driver.asm").read_text()
        self.assertEqual(driver.count("DW 73"),2)
        self.assertIn("DW 74",driver)
        self.assertIn("HWSEG EQU 07A0H",driver)
        self.assertIn("MOV WORD PTR [CURRENT_DOS_LOCATION],0840H",driver)
        self.assertIn("MOV WORD PTR [FINAL_DOS_LOCATION],0840H",driver)
        self.assertIn("MOV WORD PTR ES:[BX+16],0840H",driver)
        for name in ("ipl_floppy.asm","ipl_hdd.asm"):
            src=(ROOT/"fm11/ipl"/name).read_text().lower()
            self.assertIn("dw reserved_sectors" if name=="ipl_floppy.asm" else "dw 73",src)
            self.assertIn("cmp bx,0xd000",src)
        sysasm=(ROOT/"fm11/utils/sys.asm").read_text()
        self.assertIn("limits dw 17408,19456,20480",sysasm)
        self.assertIn("mov cx,34",sysasm)
        self.assertIn("FM11SYS5",sysasm)
        self.assertIn("FM11SYS5",(ROOT/"fm11/io/hardware.asm").read_text())
        self.assertIn("JP_CALL DD 07A00045H",(ROOT/"fm11/io/ansi.inc").read_text())
        for name in ("sys.asm","format.inc"):
            src=(ROOT/"fm11/utils"/name).read_text().lower()
            self.assertNotIn("0700h:",src)
            self.assertNotIn("07a0h:0024h",src)
        self.assertIn("07a0h:002dh",(ROOT/"fm11/utils/format.inc").read_text().lower())

    def test_cache(self):
        for end,paras in ((0x2000,0x40),(0x4000,0x200),(0x8000,0x400),(0xff00,0x800)):
            self.assertEqual(dictionary_cache_paragraphs(end),paras)
            self.assertGreater((end-paras)*16,LOAD_END+0x1000)
        driver=(ROOT/"fm11/io/driver.asm").read_text()
        for s in ("MOV DX,0040H","MOV DX,0200H","MOV DX,0400H","MOV DX,0800H",
                  "MOV CS:[FEP_CACHE_SEG],AX","MOV WORD PTR [MEMORY_SIZE],AX"):
            self.assertIn(s,driver)

    def test_relocation(self):
        image=bytearray(64)
        struct.pack_into("<H",image,8,2)
        struct.pack_into("<H",image,0x24,0)
        header=bytearray(64)
        header[:2]=b"MZ"
        struct.pack_into("<12H",header,2,128,1,2,4,0,0,0,0,0,0,0,28)
        struct.pack_into("<4H",header,28,8,0,4,2)
        flat=relocate(header+image,DRIVER_SEG)
        self.assertEqual(struct.unpack_from("<H",flat,8)[0],0x402)
        self.assertEqual(struct.unpack_from("<H",flat,0x24)[0],0x400)
if __name__=="__main__":
    unittest.main()

