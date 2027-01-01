#!/usr/bin/env python3
import struct
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from mk_boot_floppy import make, d88

class FloppyTests(unittest.TestCase):
    def test_geometries_and_files(self):
        for hd in (False, True):
            with self.subTest(hd=hd):
                total, fs, tracks, spt = (2464,4,154,8) if hd else (640,2,80,16)
                reserved, spc = (74,2) if hd else (73,1)
                boot = (reserved-72)*512
                ipl = bytearray(512)
                struct.pack_into("<HBHBHHBH",ipl,11,512,spc,reserved,2,64,total,0xf9,fs)
                ipl[510:] = b"\x55\xaa"
                io, dos, cmd = b"I"*17408,b"D"*17051,b"C"*15957
                raw = make(bytes(ipl),io,dos,cmd,hd)
                prefix = 0
                self.assertEqual(len(raw),prefix+512*total)
                self.assertEqual(raw[:512],ipl)
                disk = raw[prefix:]
                self.assertEqual(disk[:512],ipl)
                self.assertEqual(disk[512:boot],bytes(boot-512))
                self.assertEqual(disk[boot:boot+len(io)],io)
                self.assertEqual(disk[boot+len(io):boot+len(io)+len(dos)],dos)
                fat = disk[reserved*512:(reserved+fs)*512]
                self.assertEqual(fat,disk[(reserved+fs)*512:(reserved+2*fs)*512])
                root = (reserved+2*fs)*512
                data = root+2048
                def next_cluster(n):
                    k=n+n//2
                    v=int.from_bytes(fat[k:k+2],"little")
                    return v>>4 if n&1 else v&4095
                for idx,expected in enumerate((io,dos,cmd)):
                    n,size=struct.unpack_from("<HI",disk,root+32*idx+26)
                    actual=bytearray()
                    for _ in range((size+spc*512-1)//(spc*512)):
                        self.assertLess(n,0xff8)
                        start=data+(n-2)*spc*512
                        actual.extend(disk[start:start+spc*512])
                        n=next_cluster(n)
                    self.assertGreaterEqual(n,0xff8)
                    self.assertEqual(actual[:size],expected)
                image=d88(raw,hd)
                self.assertEqual(image[0x1b],0x20 if hd else 0)
                self.assertEqual(struct.unpack_from("<I",image,0x1c)[0],len(image))
                recovered=bytearray()
                for track in range(tracks):
                    pos=struct.unpack_from("<I",image,0x20+4*track)[0]
                    size=1024 if hd else 256
                    for sec in range(spt):
                        self.assertEqual(struct.unpack_from("<BBBBHBBB5sH",image,pos),(track//2,track%2,sec+1,3 if hd else 1,spt,0,0,0,b"\0"*5,size))
                        recovered.extend(image[pos+16:pos+16+size])
                        pos+=16+size
                self.assertEqual(recovered,raw)

if __name__ == "__main__":
    unittest.main()

