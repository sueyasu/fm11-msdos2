#!/usr/bin/env python3
"""HDD-1 model table and 32-bit physical range regression checks."""
import re
import unittest
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))
import mk_hdd_test as fixture
MODELS = {4: (157,4), 5: (157,6), 8: (315,2), 9: (315,4),
          10: (315,6), 12: (315,8), 20: (747,4),
          21: (747,7), 22: (747,11)}

def valid(start, blocks, capacity):
    end = start + blocks * 2
    return 1 <= blocks <= 8 and 0 <= start <= 0xffffffff and end <= min(capacity, 0xffffffff)

class Transport(unittest.TestCase):
    def test_table(self):
        text = (ROOT/'fm11/io/mdc.inc').read_text()
        rows = re.findall(r'db 0x([0-9a-f]+)\s+dd (\d+)\*(\d+)\*32', text)
        self.assertEqual({int(m,16):(int(c),int(h)) for m,c,h in rows}, MODELS)

    def test_boundaries(self):
        for c,h in MODELS.values():
            n = c*h*32
            for blocks in range(1,9):
                self.assertTrue(valid(n-2*blocks,blocks,n))
                self.assertFalse(valid(n-2*blocks+1,blocks,n))
                self.assertFalse(valid(n,blocks,n))
                self.assertFalse(valid(0xffffffff,blocks,n))
            if n > 65536:
                self.assertTrue(valid(65535,1,n))
                self.assertTrue(valid(65536,1,n))
                self.assertEqual((65536).to_bytes(4,'big'),b'\x00\x01\x00\x00')

    def test_diagnostic_contract(self):
        src = (ROOT/'fm11/utils/hddtest.asm').read_text()
        rows = re.findall(r'db (\d+)\s+dd (\d+)\*(\d+)\*32', src)
        self.assertEqual({int(m):(int(c),int(h)) for m,c,h in rows}, MODELS)
        for label in ('model','capacity','models','buf1','buf2','usage','confirm',
                      'cancelmsg','rwpass','magic','rw','writing','invert','stage'):
            self.assertEqual(len(re.findall(r'^'+label+r'\b',src,re.M)),1,label)
        for line in src.splitlines():
            if not line.lstrip().startswith(';'):
                self.assertEqual(line.count("'") % 2,0,line)
        self.assertIn('call 07a0h:0049h', src)
        self.assertIn('call 07a0h:0051h', src)
        self.assertEqual(len(re.findall(r'(?i)call\s+07a0h:004dh',src)),1)
        self.assertIn('cmp byte [rw],0',src)
        self.assertIn("magic db 'FM11-HDD1-TEST!!'",src)
        self.assertIn("db 'HDD1'", (ROOT/'fm11/io/hardware.asm').read_text())

    def test_fixture(self):
        self.assertEqual(fixture.MODELS,MODELS)
        self.assertEqual(len(fixture.MAGIC),16)
        self.assertEqual(fixture.record(65536)[:4],b'\x00\x00\x01\x00')
        self.assertEqual(fixture.record(65536,True)[:4],b'\xff\xff\xfe\xff')
        for m in MODELS:
            n=fixture.capacity(m)
            t=fixture.targets(n)
            self.assertNotIn(0,t)
            self.assertEqual(len(t),28 if n>65536 else 18)
            self.assertLess(max(t),n)
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'test.img'
            fixture.create(path,4)
            fixture.verify(path,4,False)
            with self.assertRaises(FileExistsError):
                fixture.create(path,4)
            with path.open('r+b') as f:
                for i in fixture.targets(fixture.capacity(4)):
                    f.seek(i*256)
                    f.write(fixture.record(i,True))
            fixture.verify(path,4,True)
            with self.assertRaises(ValueError):
                fixture.verify(path,4,False)
            with path.open('r+b') as f:
                f.seek(256)
                f.write(b'X')
            with self.assertRaises(ValueError):
                fixture.verify(path,4,True)

    def test_mdc_command_parameter_counts(self):
        # SET CMASK must receive 70h,00h, not 00h,00h followed by
        # ignored bytes. Otherwise the first 32 physical sectors work
        # in CHS mode and the next one fails (DOS logical LBA 0010h).
        mdc = (ROOT/'fm11/io/mdc.inc').read_text()
        helper = mdc.split('mdc_command_body:',1)[1].split('    ret',1)[0]
        self.assertEqual(helper.count('out dx,al'),1)  # command only
        cmask = mdc.split('hdd_set_binary:',1)[1].split('hdd_check_model:',1)[0]
        self.assertIn('mov al,0x11\n    call mdc_command\n    mov al,0x70\n    out dx,al\n    xor al,al\n    out dx,al\n    jmp hdd_wait',cmask)
        sense = mdc.split('hdd_check_model:',1)[1].split('call hdd_wait',1)[0]
        self.assertIn('mov al,0x14\n    call mdc_command\n    out dx,al\n    out dx,al',sense)
        # READ/WRITE still include the two leading zero bytes before
        # their four-byte address and two-byte transfer size.
        self.assertIn('call mdc_command_body\n    out dx,al                 ; drive 0\n    out dx,al                 ; reserved\n%ifdef MDC_RUN',mdc)
        # All three first-stage/resident users get the corrected helper.
        for p in ('ipl/ipl_hdd.asm','ipl/ipl_mbr.asm','io/hardware.asm'):
            src=(ROOT/'fm11'/p).read_text()
            self.assertIn('call hdd_set_binary',src)
            self.assertIn('fm11/io/mdc.inc',src)

    def test_source_contract(self):
        hw = (ROOT/'fm11/io/hardware.asm').read_text()
        mdc = (ROOT/'fm11/io/mdc.inc').read_text()
        self.assertIn('adc dx,0', hw)
        self.assertIn('cmp dx,[hdd_capacity+2]', hw)
        self.assertIn('cmp ax,[hdd_capacity]', hw)
        self.assertIn('mov ax,[cs:disk_lba_hi]', mdc)
        self.assertIn('cmp byte [legacy_protect],0',hw)
        # Shared DMA helpers serve IO.SYS; IPLs keep inline channel 2.
        self.assertIn('dma_program:', mdc)
        self.assertIn('call dma_program', mdc)
        self.assertIn('call dma_terminal', mdc)
        self.assertIn('out 0x14,al', mdc)
        # Command-ready wait with stale-result drain before every command.
        self.assertIn('hdd_drain_ready:', mdc)
        self.assertGreaterEqual(mdc.count('call hdd_drain_ready'), 3)
        self.assertIn('call disk_timer_start', mdc)
        self.assertIn('call disk_timer_pending', mdc)
        self.assertNotIn('mov bx,64', mdc)
        self.assertIn('mov word [cs:disk_error],0x0002', mdc)
        self.assertIn('mov word [cs:disk_error],0x0007', mdc)
        self.assertIn('mdc_command:', mdc)
        self.assertGreaterEqual(mdc.count('call mdc_command'), 2)

if __name__ == '__main__':
    unittest.main()
