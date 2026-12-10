#!/usr/bin/env python3
import struct
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from mk_boot_floppy import make_hdd, whole_hdd_ipl, WHOLE_MODELS
from verify_images import verify_volume

class HDDTests(unittest.TestCase):
    def test_whole_models(self):
        totals={4:10048,5:15072,8:10080,9:20160,10:30240}
        self.assertEqual(set(WHOLE_MODELS),set(totals))
        ipl=bytearray(512)
        ipl[3:11]=b"FM11DOS "
        struct.pack_into("<HBHBHHBH",ipl,11,512,8,73,2,128,20160,0xf8,12)
        ipl[510:]=b"\x55\xaa"
        files={"IO.SYS":b"I"*17408,"MSDOS.SYS":b"D"*17051,"COMMAND.COM":b"C"*15957}
        for model,total in totals.items():
            with self.subTest(model=model):
                raw=make_hdd(bytes(ipl),*files.values(),model=model)
                expected=whole_hdd_ipl(ipl,model)
                self.assertEqual(len(raw),total*512)
                self.assertEqual(raw[:512],expected)
                self.assertEqual(struct.unpack_from("<HBHBHHBH",raw,11),
                                 (512,8,73,2,128,total,0xf8,12))
                verify_volume(raw,"hdd",expected,files,
                              geometry=(total,12,128,8,0xf8,0))
        for model in (0x0c,0x14,0x15,0x16):
            with self.assertRaises(ValueError):
                make_hdd(bytes(ipl),*files.values(),model=model)

if __name__=="__main__":
    unittest.main()
