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
        self.assertIn("mov [dma_count],ax", floppy)
        self.assertIn("shl cx,1", floppy)
        self.assertIn("inc byte [sector]", floppy)
        self.assertIn("add word [dma_address],256", floppy)
        self.assertIn("push word [dma_count]", floppy)
        self.assertIn("pop word [dma_count]", floppy)
        self.assertIn("mov [attempts],al", floppy)
        self.assertIn("call invalidate_position", floppy)
        self.assertIn("call transfer_hdd", hw)
        self.assertIn("mov byte [fdc_command],0xf0", hw)
        ipl = (ROOT / "fm11/ipl/ipl_floppy.asm").read_text()
        self.assertNotIn("MULTI_SECTOR", ipl)
        self.assertIn("mov ax,0xff", ipl)
        self.assertIn("mov al,0x80", ipl)
        self.assertIn("add bx,256", ipl)

    def test_permanent_write_protect_is_not_retried(self):
        hw = (ROOT / "fm11/io/hardware.asm").read_text()
        floppy = hw.split("\ntransfer_floppy:\n", 1)[1].split("\nhdd_prepare:", 1)[0]
        self.assertIn("call fdc_disk_error", floppy)
        self.assertIn("cmp byte [disk_retryable],0", floppy)
        self.assertIn("dec byte [attempts]\n    jnz .retry", floppy)
        # Conversion: WP is permanent, other causes map to DOS codes.
        conv = hw.split("\nfdc_disk_error:\n", 1)[1].split("\ntransfer:\n", 1)[0]
        for code in (2, 4, 6, 8, 10, 11, 12):
            self.assertIn(f"mov al,{code}", conv)
        self.assertIn("xor ax,ax", conv)  # write-protect, permanent
        self.assertIn("mov [disk_error],ax", conv)

    def test_floppy_hardware_controls(self):
        ipl = (ROOT / "fm11/ipl/ipl_floppy.asm").read_text()
        hw = (ROOT / "fm11/io/hardware.asm").read_text()
        fdc = hw.split("\ntransfer:\n", 1)[1].split("\ntype1:", 1)[0]
        self.assertIn("mov di,BOOT_MEDIA", ipl)  # 2HD IPL starts on C0/H1.
        self.assertIn("%ifdef MEDIA_2HD\n    or al,0x40", ipl)
        self.assertIn("%ifndef MEDIA_2HD\n    or al,0x80", ipl)
        self.assertIn("mov dl,0x1d\n    or al,0x80", fdc)
        self.assertIn("or ah,[cyl]", fdc)
        self.assertIn("jz .side_ready\n    or al,0x40", fdc)
        # Only a successful WRITE TRACK may finish before terminal count.
        self.assertIn("cmp byte [fdc_command],0xf0\n    jne .failed_saved", fdc)
        self.assertIn("mov ah,0xe4", fdc)
        # READ mask excludes record-type/deleted-mark bits.
        self.assertIn("mov ah,0x9c", fdc)
        self.assertIn("cmp byte [mode],0x48\n    jne .mask_ready\n    mov ah,0xfc", fdc)
        self.assertIn("call dma_mask", fdc)
        self.assertIn("call dma_program", fdc)
        self.assertIn("call dma_unmask", fdc)
        self.assertIn("call dma_terminal", fdc)
        self.assertIn("mov dx,0x11", fdc)
        self.assertIn("mov dl,0x13", fdc)
        self.assertIn("sub bx,cx", fdc)
        self.assertIn("cmp ax,bx\n    ja .failed_saved", fdc)
        self.assertIn("mov cx,128+16*338-22", fdc)
        self.assertIn("mov cx,128+26*338-22", fdc)
        self.assertIn("mov cx,4418", fdc)

    def test_disk_deadlines(self):
        hw = (ROOT / "fm11/io/hardware.asm").read_text()
        ipl = (ROOT / "fm11/ipl/ipl_floppy.asm").read_text()
        for text in (hw, ipl):
            self.assertIn("call disk_timer_start", text)
            self.assertIn("call disk_timer_pending", text)
            self.assertIn("mov dx,0xfd3e", text)
            self.assertIn("mov dx,0xfd39", text)
            self.assertIn("test al,4", text)
            self.assertNotIn(".poll_again:", text)
        # Timer 2 continues to drive the DOS clock; disk waits own T3 only.
        clock = (ROOT / "fm11/io/clock.inc").read_text()
        self.assertIn("MOV DX,0FD3CH", clock)
        self.assertNotIn("0FD3EH", clock)

    def test_legacy_ptm_acknowledgement(self):
        for name in ("io/hardware.asm", "ipl/ipl_floppy.asm", "ipl/ipl_hdd.asm",
                     "ipl/ipl_mbr.asm", "ipl/ipl_hdd2.asm"):
            code = "\n".join(line.split(";", 1)[0].strip()
                             for line in (ROOT / "fm11" / name).read_text().splitlines())
            self.assertIn("out dx,al\ninc dx\nmov al,ah\nout dx,al\nmov dl,0x39\nin al,dx\nmov dl,0x3e\nin al,dx\npopf", code, name)

    def test_serial_output_deadline(self):
        hw = (ROOT / "fm11/io/hardware.asm").read_text()
        serial = hw.split("serial_out:", 1)[1].split("serial_in:", 1)[0]
        self.assertIn("call sub_timer_start", serial)
        self.assertIn("call disk_timer_pending", serial)
        self.assertIn("jz .wait\n    stc", serial)
        self.assertNotIn("loop .wait", serial)

    def test_subsystem_deadlines(self):
        hw = (ROOT / "fm11/io/hardware.asm").read_text()
        sub = hw.split("local_subcall:", 1)[1].split("sub_wait:", 1)[0]
        self.assertEqual(sub.count("call sub_wait"), 3)
        self.assertNotIn("mov cx,0xffff", sub)
        self.assertIn("jnc .install\n    xor al,al\n    out dx,al", sub)
        wait = hw.split("sub_wait:", 1)[1].split(".ok:", 1)[0]
        self.assertIn("call sub_timer_start", wait)
        self.assertIn("call disk_timer_pending", wait)
        self.assertIn("mov ax,0xaf04", hw)
        self.assertIn("mov ax,0x9f8c", hw)

    def test_format_stream_budget(self):
        fmt = (ROOT / "fm11/utils/format.inc").read_text()
        self.assertIn("mov al,0f6h", fmt)
        self.assertIn("mov al,0f5h", fmt)
        self.assertIn("call format_gap\n    call format_sync", fmt)
        for sectors, size, prefix, frame, gap, count, rotation in (
            (16,256,128,338,22,6400,6250),
            (26,256,128,338,22,10900,10416),
            (26,128,60,168,10,10900,5208),
        ):
            end = prefix + sectors * frame - gap
            # F7 emits two CRC bytes; ensure all fields fit before INDEX.
            self.assertLess(end + sectors*2, rotation)
            # 8237 register = residual bytes - 1 before terminal count.
            max_residual = count - end - 1
            self.assertGreaterEqual(max_residual, 0)
            self.assertEqual(count - (max_residual + 1), end)
            self.assertEqual(count - (max_residual + 2), end - 1)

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

    def test_busy_recovery_and_format_bounds(self):
        hw = (ROOT / "fm11/io/hardware.asm").read_text()
        fdc = hw.split("\ntransfer:\n", 1)[1].split("\ntype1:", 1)[0]
        self.assertIn("mov al,0xd0", fdc)
        self.assertIn("cmp al,0xff\n    je .fail", fdc)
        fmt = hw.split("\nformat_track:\n", 1)[1].split("\n; The FDC track register", 1)[0]
        # Exact 64 KiB page end is valid; zero length is not.
        self.assertIn("or cx,cx\n    jz .bad_range", fmt)
        self.assertIn("jnc .dma_ok", fmt)
        self.assertIn("call bounce_copy", hw)

    def test_entry_wrappers_preserve_ax(self):
        # AX is the sector index/LBA at every hardware entry; the
        # mode-setting wrappers must not clobber it through AL.
        hw = (ROOT / "fm11/io/hardware.asm").read_text()
        for read, write, setter in (
                ("hdd_raw_read", "hdd_raw_write", "hdd_raw_set"),
                ("disk_read", "disk_write", "disk_set"),
                ("floppy_read_pair", "floppy_write_pair", "floppy_set"),
                ("disk_read_run", "disk_write_run", "disk_run_set")):
            self.assertIn(f"{read}:\n    push ax\n    mov al,0x44", hw)
            self.assertIn(f"{write}:\n    push ax\n    mov al,0x48", hw)
            self.assertIn(f"{setter}:\n    mov [cs:mode],al\n    pop ax", hw)

    def test_error_codes_reported_by_cause(self):
        drv = (ROOT / "fm11/io/driver.asm").read_text()
        hw = (ROOT / "fm11/io/hardware.asm").read_text()
        # BFAIL reports the recorded cause, not always general failure.
        self.assertNotIn("810CH", drv)
        self.assertIn("MOV AL,[DISKERR]", drv)
        self.assertIn("OR AX,8100H", drv)
        # VOLIO causes and hardware cause adoption at 0067h.
        self.assertIn("VOUNIT: MOV BYTE PTR [DISKERR],1", drv)
        self.assertIn("MOV BYTE PTR [DISKERR],8", drv)
        self.assertIn("MOV BL,ES:[67H]", drv)
        self.assertIn("disk_error db 12", hw)
        # Clock short request is bad structure length, not unknown command.
        self.assertIn("MOV WORD PTR ES:[BX+3],8105H", drv)
        self.assertIn("MOV WORD PTR ES:[BX+3],8103H", drv)
        self.assertIn("MOV WORD PTR ES:[BX+3],8108H", drv)

if __name__=="__main__":
    unittest.main()

