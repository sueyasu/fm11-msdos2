#!/usr/bin/env python3
import struct
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from mk_boot_floppy import make_hdd

class HDDTests(unittest.TestCase):
    def test_m2233b(self):
        ipl=bytearray(512)
        struct.pack_into("<HBHBHHBH",ipl,11,512,8,73,2,128,20160,0xf8,8)
        ipl[510:]=b"\x55\xaa"
        files=(b"I"*17408,b"D"*17051,b"C"*15957)
        raw=make_hdd(bytes(ipl),*files)
        self.assertEqual(len(raw),315*4*32*256)
        self.assertEqual(raw[:512],ipl)
        self.assertEqual(raw[512:17920],files[0])
        self.assertEqual(raw[17920:17920+len(files[1])],files[1])
        fat=raw[73*512:81*512]
        self.assertEqual(fat[:3],b"\xf8\xff\xff")
        self.assertEqual(fat,raw[81*512:89*512])
        root=89*512
        data=97*512
        self.assertLess((20160-97)//8,4085)
        for index,expected in enumerate(files):
            n,size=struct.unpack_from("<HI",raw,root+32*index+26)
            actual=bytearray()
            self.assertEqual(size,len(expected))
            for _ in range((size+4095)//4096):
                self.assertGreaterEqual(n,2)
                self.assertLess(n,0xff8)
                start=data+(n-2)*4096
                actual.extend(raw[start:start+4096])
                k=n+n//2
                value=int.from_bytes(fat[k:k+2],"little")
                n=value>>4 if n&1 else value&4095
            self.assertGreaterEqual(n,0xff8)
            self.assertEqual(actual[:size],expected)

if __name__=="__main__":
    unittest.main()
