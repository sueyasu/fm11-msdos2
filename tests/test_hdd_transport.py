#!/usr/bin/env python3
"""HDD-1 model table and 32-bit physical range regression checks."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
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
        self.assertIn('call 0760h:0049h', src)
        self.assertIn('call 0760h:0051h', src)
        self.assertNotIn('call 0760h:004Dh', src.upper().replace('CALL','call').replace('H:', 'h:'))
        self.assertNotRegex(src, r'(?i)call\s+0760h:004dh')
        self.assertIn("db 'HDD1'", (ROOT/'fm11/io/hardware.asm').read_text())

    def test_source_contract(self):
        hw = (ROOT/'fm11/io/hardware.asm').read_text()
        mdc = (ROOT/'fm11/io/mdc.inc').read_text()
        self.assertIn('adc dx,0', hw)
        self.assertIn('cmp dx,[hdd_capacity+2]', hw)
        self.assertIn('cmp ax,[hdd_capacity]', hw)
        self.assertIn('mov ax,[cs:disk_lba_hi]', mdc)
        self.assertIn('cmp byte [hdd_detected],9',hw)

if __name__ == '__main__':
    unittest.main()
