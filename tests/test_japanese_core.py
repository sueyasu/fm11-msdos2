#!/usr/bin/env python3
"""Validate generated-source switches and test fixtures without DOSBox."""
import sys
import tempfile
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))
from build_core import clean, write_text, edit
from patch_japanese import patch_japanese, patch_sysinit
from mk_jp_fixture import batch_fixture

class JapaneseCore(unittest.TestCase):
    def test_patches(self):
        with tempfile.TemporaryDirectory() as tmp:
            work=Path(tmp)
            for path in (ROOT/"upstream/source").glob("*.ASM"):
                write_text(work/path.name,clean(path.read_bytes()))
            patch_japanese(work,edit)
            patch_sysinit(work,edit)
            self.assertIn(b"KANJI EQU TRUE",(work/"STDSW.ASM").read_bytes())
            self.assertIn(b"KANJI   EQU     TRUE",(work/"COMSW.ASM").read_bytes())
            self.assertIn(b"JP_LAST_WIDTH PROC",(work/"STRIN.ASM").read_bytes())
            self.assertIn(b"JP_SKIP_FULL:",(work/"FCB.ASM").read_bytes())
            self.assertIn(b"0EFH",(work/"FCB.ASM").read_bytes())
            self.assertIn(b"0EFH",(work/"TCODE2.ASM").read_bytes())
            self.assertIn(b"0EFH",(work/"SYSINIT.ASM").read_bytes())
            sysinit=(work/"SYSINIT.ASM").read_bytes()
            self.assertIn(b'DB 9,"FEPSTATUS",\'J\'',sysinit)
            self.assertNotIn(b'\\"FEPSTATUS\\"',sysinit)
            self.assertIn(b"JMP NEAR PTR GETSHPARMS",sysinit)
            self.assertIn(b"JMP NEAR PTR ENDSH",sysinit)
            self.assertEqual(sysinit.count(b"JP_SHELL_PARAM_MORE:"),1)
            self.assertRegex(sysinit,rb"(?m)^PARMLOOP:\s*\n[ \t]*CALL[ \t]+GETCHR[^\n]*\n[ \t]*CMP[ \t]+AL,\" \"[^\n]*\n[ \t]*JAE JP_SHELL_PARAM_MORE")
            self.assertRegex(sysinit,rb"(?m)^STORESHELL:[\s\S]*?CMP[ \t]+AL,\" \"[^\n]*\n[ \t]*JB[ \t]+ENDSH\b")

            self.assertIn(b"IBMJAPAN        EQU     FALSE",(work/"COMSW.ASM").read_bytes())
    def test_sort_allocation(self):
        import struct
        from build_utilities import limit_sort_allocation
        for minimum in (0, 8, 32):
            raw=bytearray(64)
            raw[:2]=b"MZ"
            struct.pack_into("<HH",raw,10,minimum,0xffff)
            fixed=limit_sort_allocation(raw)
            self.assertEqual(struct.unpack_from("<HH",fixed,10),
                             (minimum,max(minimum,1)))
            self.assertEqual(fixed[:12],raw[:12])
            self.assertEqual(fixed[14:],raw[14:])
        self.assertEqual(0xfff*16,65520)
        self.assertGreater(0x17*16-262,0)

    def test_utility_patches(self):
        from patch_utilities import PATCHES, patch_chkdsk
        with tempfile.TemporaryDirectory() as tmp:
            work=Path(tmp)
            for path in (ROOT/"upstream/source").glob("*.ASM"):
                write_text(work/path.name,clean(path.read_bytes()))
            for patch in PATCHES.values():
                patch(work)
            patch_chkdsk(work)
            self.assertIn(b"MOV     BX,0FFFH",(work/"SORT.ASM").read_bytes())
            self.assertIn(b"SUB CX,MAXREC + 6",(work/"SORT.ASM").read_bytes())
            self.assertIn(b"JP_FC_TOKEN:",(work/"FC.ASM").read_bytes())
            self.assertIn(b"JP_DEBUG_LEAD:",(work/"DEBCOM2.ASM").read_bytes())
            self.assertIn(b"JP_DIR_SCAN:",(work/"EDLIN.ASM").read_bytes())
            self.assertIn(b"JP_SCAN_ADVANCE:",(work/"EDLPROC.ASM").read_bytes())
            self.assertIn(b"JP_FIND_SCAN:",(work/"FIND.ASM").read_bytes())
            self.assertIn(b"JP_MORE_COUNT:",(work/"MORE.ASM").read_bytes())
            self.assertIn(b"JP_PARENT_SCAN:",(work/"CHKPROC.ASM").read_bytes())
            self.assertIn(b"JP_FCB_BYTE:",(work/"CHKDSK.ASM").read_bytes())

    def test_batch(self):
        data=batch_fixture()
        self.assertIn(b"\x95\x5c\x83\x5c.TST",data)
        self.assertIn(b"\x95\x5c\x94\x5c.TST",data)
        self.assertTrue(data.endswith(b"JPAPI\r\n"))
if __name__=="__main__":
    unittest.main()
