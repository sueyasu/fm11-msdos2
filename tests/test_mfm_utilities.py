#!/usr/bin/env python3
"""MFM-4 contracts for the resident ABI, SYS, FORMAT and embedded IPLs."""
import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from boot_layout import IO_SIZE, DOS_LIMIT, DRIVER_LIMIT
from verify_images import FILES, GEOMETRY


class MfmUtilities(unittest.TestCase):
    def setUp(self):
        self.sys = (ROOT/"fm11/utils/sys.asm").read_text()
        self.fmt = (ROOT/"fm11/utils/format.inc").read_text()
        self.hw = (ROOT/"fm11/io/hardware.asm").read_text()

    def test_abi_and_legacy_rejection(self):
        self.assertIn("signature db 'FM11SYS5'", self.sys)
        self.assertIn("db 'FM11SYS5'", self.hw)
        self.assertNotIn("FM11SYS4", self.sys)
        self.assertNotIn("07a0h:0024h", self.sys+self.fmt)
        # The resident signature guard precedes all disk operations.
        self.assertLess(self.sys.index("repe cmpsb"), self.sys.index(".parsed:"))
        # Check source IO.SYS on both preflight and the actual transfer.
        load = self.sys.split("\nload_file:", 1)[1].split("\nstore_file:", 1)[0]
        self.assertIn("cmp bp,3", load)
        self.assertIn("cmp word [length],17408", load)
        self.assertIn(f"mov di,buffer+{DRIVER_LIMIT}+1ch", load)
        self.assertIn("mov si,signature", load)
        self.assertIn("repe cmpsb", load)
        self.assertIn("jne .incompatible", load)
        self.assertIn("call load_file", self.sys.split(".preflight:",1)[1].split(".ask:",1)[0])
        self.assertIn("call load_file", self.sys.split(".copy:",1)[1].split(".next:",1)[0])

    def test_bpb_offsets_and_ipl_padding(self):
        self.assertIn("sub ax,[si+14]", self.sys)
        self.assertIn("mov ax,[si+14]\n    sub ax,72\n    mov [reserved],ax", self.sys)
        self.assertIn("mov cx,34", self.sys)
        self.assertIn("mov cx,38", self.sys)
        self.assertIn("cmp bx,ipl2hd", self.sys)
        self.assertIn("mov cx,256\n    rep stosw\n    mov bx,buffer\n    mov cx,2", self.sys)
        volume = self.fmt.split("format_volume:",1)[1].split("whole_prepare:",1)[0]
        self.assertIn("add ax,[si+14]", volume)
        self.assertIn("mov dx,[si+14]", volume)
        self.assertIn("add dx,[si+22]", volume)
        self.assertNotRegex(volume,r"(?:add ax|mov dx),73\b")
        self.assertIn("cmp byte [format_media],1\n    jne .write_ipl\n    inc cx", volume)
        for media, geometry in GEOMETRY.items():
            total,fs,roots,spc,marker,_ = geometry
            reserved = 74 if media=="2hd" else 73
            boot = reserved-(IO_SIZE+DOS_LIMIT)//512
            self.assertEqual(boot,2 if media=="2hd" else 1)
            self.assertEqual(boot+34+38,reserved)
            end=reserved+2*fs+roots//16
            self.assertLess(end,total)
            if media=="2hd":
                self.assertEqual((reserved,reserved+fs,end),(74,78,86))
                self.assertEqual(end%2,0)
                self.assertEqual((total-end)//spc,1189)

    def test_absolute_write_failure_diagnostics(self):
        writer = self.sys.split("\nabsolute_write:",1)[1].split("\nwrite_failure:",1)[0]
        self.assertIn("mov [write_lba],dx",writer)
        self.assertIn("mov [write_count],cx",writer)
        self.assertIn("int 26h\n    pop si",writer)
        self.assertIn("jnc .ok\n    mov [write_status],ax",writer)
        self.assertIn("mov word [write_status],0ffffh",writer)
        handler=self.sys.split("\nwrite_failure:",1)[1].split("\nusage:",1)[0]
        self.assertIn("mov al,[es:67h]",handler)
        for val in ("write_lba", "write_count", "write_status"):
            self.assertIn(f"mov ax,[{val}]\n    call print_hex_word",handler)
        self.assertEqual((self.sys+self.fmt).count("\nprint_hex_byte:"),1)

    def test_native_mfm_write_track(self):
        self.assertIn("mov byte [track_sectors],8",self.fmt)
        self.assertIn("mov word [sector_bytes],1024",self.fmt)
        self.assertIn("mov byte [size_code],3",self.fmt)
        self.assertNotIn(".fm_index",self.fmt)
        self.assertNotIn("mov word [sector_bytes],128",self.fmt)
        # Final data CRC token must be consumed before index termination.
        for count,size,frame,dma,rotation in ((16,256,338,6400,6250),
                                                (8,1024,1106,10900,10416)):
            self.assertEqual(frame,size+82)
            consumed=128+count*frame-22
            self.assertIn(f"mov cx,128+{count}*{frame}-22",self.hw)
            self.assertLessEqual(consumed+count*2,rotation)
            self.assertLessEqual(consumed,dma)

    def test_all_boot_image_utility_packaging(self):
        self.assertIn("SYS.COM",FILES)
        self.assertIn("FORMAT.COM",FILES)
        makefile=(ROOT/"Makefile").read_text()
        self.assertIn("MSDOS.SYS COMMAND.COM CHKDSK.COM SYS.COM FORMAT.COM FDISK.COM",makefile)
        for line in makefile.splitlines():
            if "tools/mk_boot_floppy.py --" in line:
                self.assertIn("--sys $(SYS) --format $(FORMAT)",line)
        jp=(ROOT/"tools/mk_jp_fixture.py").read_text()
        self.assertIn('syscom=(system/"SYS.COM").read_bytes()',jp)
        self.assertIn('formatcom=(system/"FORMAT.COM").read_bytes()',jp)
        self.assertIn('("chkdsk","syscom","formatcom")',jp)

    def test_built_com_images(self):
        build = ROOT/"build"
        paths=[build/"system"/n for n in ("SYS.COM","FORMAT.COM")]
        if not all(p.exists() for p in paths):
            self.skipTest("make test-build first (requires NASM)")
        for path in paths:
            code=path.read_bytes()
            self.assertIn(b"FM11SYS5",code)
            self.assertNotIn(b"FM11SYS4",code)
            self.assertLess(len(code),0xff00)
            for media,geometry in GEOMETRY.items():
                total,fats,roots,spc,marker,_=geometry
                ipl=(build/f"ipl_{media}.bin").read_bytes()
                self.assertEqual(len(ipl),512)
                self.assertEqual(ipl[510:],b"\x55\xaa")
                self.assertEqual(struct.unpack_from("<HBHBHHBH",ipl,11),
                                 (512,spc,74 if media=="2hd" else 73,2,roots,total,marker,fats))
                self.assertIn(ipl,code)


if __name__=="__main__":
    unittest.main()
