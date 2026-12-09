#!/usr/bin/env python3
import struct
import sys
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))
from mk_hdd_partitioned import layout, vbr, make_partitioned, verify_partitioned, MODELS, capacity

class Partitions(unittest.TestCase):
    def test_layout(self):
        for model in MODELS:
            parts=layout(model)
            self.assertTrue(1<=len(parts)<=4)
            end=2
            for start,n in parts:
                self.assertGreaterEqual(start,end)
                self.assertTrue(113<=n<=32768)
                self.assertLess((n-105)//8,4085)
                end=start+n
                self.assertLessEqual(end,capacity(model)//2)
        self.assertEqual(len(layout(0x16)),4)

    def test_image(self):
        mbr=(ROOT/"build/ipl_mbr.bin").read_bytes()
        stage=(ROOT/"build/ipl_hdd2.bin").read_bytes()
        self.assertEqual(len(mbr),512)
        self.assertEqual(len(stage),512)
        self.assertEqual(stage[:8],b"\xeb\x06H2IPL1")
        self.assertEqual(mbr[446:510],bytes(64))
        io=b"I"*17408
        dos=b"D"*17051
        image=make_partitioned(0x16,mbr,stage,io,dos,b"C"*15957,active=3)
        files={"IO.SYS":io,"MSDOS.SYS":dos,"COMMAND.COM":b"C"*15957}
        verify_partitioned(image,0x16,mbr,stage,files,active=3)
        for off in (446,512,16*512+512,16*512+73*512):
            image[off]^=1
            with self.assertRaises(ValueError):
                verify_partitioned(image,0x16,mbr,stage,files,active=3)
            image[off]^=1
        self.assertEqual(len(image),capacity(0x16)*256)
        self.assertEqual(image[512:1024],stage)
        for i,(start,n) in enumerate(layout(0x16)):
            off=start*512
            self.assertEqual(image[446+16*i],0x80 if i==3 else 0)
            self.assertEqual(struct.unpack_from("<II",image,454+16*i),(start,n))
            self.assertEqual(image[off:off+512],vbr(n))
            self.assertEqual(image[off+512:off+512+len(io)],io)
            self.assertEqual(image[off+17920:off+17920+len(dos)],dos)
            self.assertEqual(image[off+73*512:off+73*512+3],b"\xf8\xff\xff")
            self.assertEqual(image[off+73*512:off+85*512],image[off+85*512:off+97*512])

if __name__=="__main__":
    unittest.main()
