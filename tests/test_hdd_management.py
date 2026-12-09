#!/usr/bin/env python3
import sys
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))
from mk_hdd_partitioned import layout, vbr, MODELS

class Management(unittest.TestCase):
    def test_format_geometry(self):
        for model in MODELS:
            for start,n in layout(model):
                b=vbr(n)
                self.assertEqual(b[11:19],bytes([0,2,8,73,0,2,128,0]))
                self.assertEqual(int.from_bytes(b[19:21],"little"),n)
                self.assertEqual(b[21:24],bytes([0xf8,12,0]))
                self.assertLessEqual(105,n)
    def test_contract(self):
        src=(ROOT/"fm11/utils/fdisk.asm").read_text()
        self.assertIn("Command (m for help):",src)
        self.assertIn("find_gap:",src)
        self.assertIn("validate_table:",src)
        self.assertNotIn("mov dx,105",src)
        self.assertIn("mov byte [es:5ah],1",src)
        self.assertIn("call 07a0h:004dh",src)
        self.assertNotIn("FM11H2N ",src)
        self.assertIn("test [newmask],al",src)
        self.assertEqual(src.count("call 07a0h:004dh"),1)
        self.assertIn("commit_mbr:",src)
        sysasm=(ROOT/"fm11/utils/sys.asm").read_text()
        fmt=(ROOT/"fm11/utils/format.inc").read_text()
        self.assertIn("call partition_template",sysasm)
        self.assertIn("mov word [part_ipl+9],2050h",sysasm)
        self.assertIn("mov word [buffer+9],204eh",fmt)
        drv=(ROOT/"fm11/io/driver.asm").read_text()
        self.assertIn("CMP BYTE PTR ES:[5AH],0",drv)
        self.assertTrue((ROOT/"build/system/FDISK.COM").stat().st_size<65536-256)
if __name__=="__main__":
    unittest.main()
