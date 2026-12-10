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
    def test_whole_disk_contract(self):
        fdisk=(ROOT/"fm11/utils/fdisk.asm").read_text()
        fmt=(ROOT/"fm11/utils/format.inc").read_text()
        sysasm=(ROOT/"fm11/utils/sys.asm").read_text()
        dispatch=fdisk[fdisk.index("loop_cmd:"):fdisk.index("help:")]
        self.assertLess(dispatch.index("cmp al,'c'"),dispatch.index("cmp byte [native],1"))
        self.assertLess(dispatch.index("cmp al,'w'"),dispatch.index("cmp byte [native],1"))
        clear=fdisk[fdisk.index("clear_table:"):fdisk.index("line:")]
        for marker in ("rep stosw","mov byte [native],0","mov byte [dirty],1",
                       "mov byte [replace_table],0","mov byte [newmask],0"):
            self.assertIn(marker,clear)
        self.assertNotIn("call write_lba",clear)
        self.assertIn("call whole_prepare",sysasm)
        self.assertIn("call whole_raw_write",sysasm)
        self.assertIn("call whole_format",sysasm)
        prepare=fmt[fmt.index("whole_prepare:"):fmt.index("whole_format:")]
        self.assertIn("or dx,dx",prepare)
        self.assertNotIn("[es:59h]",prepare)
        whole=fmt[fmt.index("whole_format:"):fmt.index("whole_raw_write:")]
        self.assertLess(whole.index("int 21h"),whole.index("mov byte [es:5ah],1"))
        self.assertIn("call 07a0h:004dh",fmt)
        install=fmt[fmt.index("whole_install:"):fmt.index("whole_disk db")]
        self.assertIn("add dx,105",install)
        self.assertIn("mov dx,73",install)
        self.assertIn("mov dx,85",install)
        self.assertIn("mov dx,97",install)
        self.assertGreater(install.index("mov bx,iplhdd"),install.index("mov bx,whole_root"))
        self.assertNotIn("call store_file",install)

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
