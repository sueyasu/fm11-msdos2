#!/usr/bin/env python3
"""Packed Japanese IO.SYS layout and independent host round trips."""
import random
import struct
import sys
import unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))
from io_pack import linked_split, compress, decompress, SCRATCH_SEG
from build_io import relocate


class IOPack(unittest.TestCase):
    def test_roundtrip(self):
        rng = random.Random(42)
        for n in (0,1,3,4,7,8,9,33,34,35,2047,2048,2049,6909,12288):
            for data in (bytes(rng.randrange(256) for _ in range(n)),
                         bytes(n),(b"abcd"*((n+3)//4))[:n]):
                self.assertEqual(decompress(compress(data),n),data)
        self.assertLess(len(compress(b"abcd"*2000)),1024)

    def test_split_stream(self):
        # Mirror boot staging with the reported 6032-byte compressed
        # stream, a 230-byte wrapper and illustrative hardware sizes.
        packed=bytes(i&255 for i in range(6032))
        for hwsize in (1024,1536,1800):
            stub=bytes(230)
            first=min(len(packed),6144-len(stub))
            tail=packed[first:]
            image=(stub+packed[:first]).ljust(6144,b"\0")
            image+=bytes(hwsize)+tail
            image=image.ljust(8192,b"\0")
            restored=image[len(stub):len(stub)+first]+image[6144+hwsize:6144+hwsize+len(tail)]
            self.assertEqual(len(image),8192)
            self.assertEqual(restored,packed)

    def test_invalid(self):
        for packed,size in ((b"",1),(b"\0",1),(b"\1\0",3),
                            (b"\1\0\0",3),(b"\2A\0\0",3),
                            (b"\0AB",1)):
            with self.assertRaises(ValueError):
                decompress(packed,size)

    def test_map(self):
        report = """Start Stop Length Name Class
00000H 0001AH 0001BH CODE BIOS
00020H 0003FH 00020H SYSINITSEG SYSTEM_INIT
"""
        self.assertEqual(linked_split(report),0x20)
        with self.assertRaises(ValueError):
            linked_split(report.replace("00020H 0003FH","00021H 00040H"))

    def test_split_fixups(self):
        # Driver's far target is in SYSINIT; SYSINIT's far target is
        # in driver. Both offsets within their segments stay unchanged.
        image = bytearray(64)
        struct.pack_into("<H",image,8,2)
        struct.pack_into("<H",image,0x24,0)
        header = bytearray(64)
        header[:2] = b"MZ"
        struct.pack_into("<12H",header,2,128,1,2,4,0,0,0,0,0,0,0,28)
        struct.pack_into("<4H",header,28,8,0,4,2)
        raw = header+image
        legacy = relocate(raw,0x400)
        split = relocate(raw,0x400,0x20)
        self.assertEqual(struct.unpack_from("<H",legacy,8)[0],0x402)
        self.assertEqual(struct.unpack_from("<H",split,8)[0],SCRATCH_SEG+2)
        self.assertEqual(struct.unpack_from("<H",split,0x24)[0],0x400)
        struct.pack_into("<H",raw,64+8,3)
        with self.assertRaises(ValueError):
            relocate(raw,0x400,0x20)


if __name__ == "__main__":
    unittest.main()
