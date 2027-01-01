#!/usr/bin/env python3
"""Verify CHKDSK is an ordinary FAT12 root file on every boot medium."""
import struct
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from mk_boot_floppy import make, make_hdd

class ChkdskImageTests(unittest.TestCase):
    def test_all_media(self):
        payload = bytes(range(256))*41 + b"CHKDSK"
        for media, total, fats, roots, spc, marker, prefix in (
            ("2d", 640, 2, 64, 1, 0xf9, 0),
            ("2hd", 2464, 4, 64, 2, 0xf9, 0),
            ("hdd", 20160, 12, 128, 8, 0xf8, 0),
        ):
            with self.subTest(media=media):
                reserved=74 if media=="2hd" else 73
                ipl=bytearray(512)
                struct.pack_into("<HBHBHHBH",ipl,11,512,spc,reserved,2,roots,total,marker,fats)
                ipl[510:]=b"\x55\xaa"
                args=(bytes(ipl),b"I"*17408,b"D"*17051,b"C"*15957)
                raw=(make_hdd(*args,chkdsk=payload,syscom=b'SYS',formatcom=b'FORMAT') if media=="hdd" else
                     make(*args,hd=media=="2hd",chkdsk=payload,syscom=b'SYS',formatcom=b'FORMAT'))
                disk=raw[prefix:]
                root=(reserved+2*fats)*512
                start=root+roots*32
                fat=disk[reserved*512:(reserved+fats)*512]
                entry=disk[root+96:root+128]
                self.assertEqual(disk[root+128:root+139],b'SYS     COM')
                self.assertEqual(disk[root+160:root+171],b'FORMAT  COM')
                for slot, expected in ((4,b'SYS'),(5,b'FORMAT')):
                    c,n=struct.unpack_from('<HI',disk,root+slot*32+26)
                    self.assertEqual(n,len(expected))
                    off=start+(c-2)*spc*512
                    self.assertEqual(disk[off:off+n],expected)
                self.assertEqual(entry[:11],b"CHKDSK  COM")
                self.assertEqual(entry[11],0x20)
                cluster,size=struct.unpack_from("<HI",entry,26)
                self.assertEqual(size,len(payload))
                recovered=bytearray()
                for _ in range((size+spc*512-1)//(spc*512)):
                    self.assertGreaterEqual(cluster,2)
                    self.assertLess(cluster,0xff8)
                    offset=start+(cluster-2)*spc*512
                    recovered.extend(disk[offset:offset+spc*512])
                    k=cluster+cluster//2
                    value=int.from_bytes(fat[k:k+2],"little")
                    cluster=value>>4 if cluster&1 else value&0xfff
                self.assertGreaterEqual(cluster,0xff8)
                self.assertEqual(recovered[:size],payload)
                self.assertEqual(disk[(reserved-72)*512:(reserved-72)*512+len(args[1])],args[1])

if __name__=="__main__":
    unittest.main()
