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

    def test_integration_fixture(self):
        from mk_jp_fixture import ansi_fixture
        data=ansi_fixture()
        for seq in (b"\x1b[1m",b"\x1b[22m",b"\x1b[7m",b"\x1b[27m",
                    b"\x1b7",b"\x1b8",b"\x1b[?25l",b"\x1b[?25h"):
            self.assertIn(seq,data)
        self.assertNotIn(b"\x1b[6n",data) # TYPE cannot consume a report
        src=(ROOT/"fm11/utils/jptest.asm").read_text()
        self.assertIn("call ansi_test",src)
        self.assertIn("JP-6D ANSI PASS",src)
        self.assertIn("JP-6D ANSI FAIL",src)
        self.assertIn("mov cx,0ffffh",src)
        self.assertIn("mov ah,06h",src)
        self.assertIn("mov ax,4c02h",src)
        self.assertIn("95h,5ch,1bh,'[6n'",src)

    def test_portable_probe(self):
        src=(ROOT/"fm11/utils/jp7.asm").read_text().lower()
        for api in ("4ah","48h","49h","45h","4200h","4eh","4fh","56h","3800h"):
            self.assertIn(api,src)
        self.assertNotIn("int 10h",src)
        self.assertNotIn("int 16h",src)
        self.assertIn("jp-7 portable api pass",src)
        self.assertIn("jp-7 portable api fail stage",src)

    def test_application_fixture(self):
        from jp7_apps import app_files, app_source, app_batch
        self.assertIn(b"95H,5CH,83H,61H",app_source())
        self.assertIn(b"MOV AX,DATA",app_source())
        self.assertIn(b"JP-7B MASM/LINK PASS",app_batch())
        self.assertIn(b"\r\nMASM\r\n",app_batch())
        self.assertIn(b"Source filename: APTEST",app_batch())
        self.assertIn(b"Object filename: APRUN",app_batch())
        self.assertIn(b"LINK APRUN.OBJ;",app_batch())
        self.assertEqual(bytes.fromhex("955c8361").decode("shift_jis"),"表ヂ")
        self.assertIn(b"\r\nAPRUN.EXE\r\n",app_batch())
        self.assertNotIn(b"\r\nAPTEST\r\n",app_batch())
        self.assertNotIn(b"@ECHO",app_batch())
        self.assertEqual([name for name,_ in app_files()],
                         ["MASM.EXE","LINK.EXE","APTEST.ASM","APTEST.BAT"])
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"msvgen.exe"
            p.write_bytes(b"MZ")
            self.assertEqual(app_files(Path(tmp))[-1],("MSVGEN.EXE",b"MZ"))
            (Path(tmp)/"too-long-name.exe").write_bytes(b"MZ")
            with self.assertRaises(ValueError):
                app_files(Path(tmp))

    def test_batch(self):
        data=batch_fixture()
        self.assertIn(b"\x95\x5c\x83\x5c.TST",data)
        self.assertIn(b"\x95\x5c\x94\x5c.TST",data)
        self.assertTrue(data.endswith(b"JPAPI\r\n"))
if __name__=="__main__":
    unittest.main()
