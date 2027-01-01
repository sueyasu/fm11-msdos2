#!/usr/bin/env python3
"""Verify pinned utility bytes, FAT chains and directory entries on every medium."""
import hashlib
import json
import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from mk_boot_floppy import make, make_hdd, standard_commands, dos_name

class StandardUtilities(unittest.TestCase):
    def test_images(self):
        utilities = standard_commands(ROOT / "upstream/bin")
        manifest = {f["path"]: f for f in json.loads((ROOT / "upstream-manifest.json").read_text())["files"]}
        for name, data in utilities:
            entry = manifest["bin/" + name]
            self.assertEqual(len(data), entry["size"])
            self.assertEqual(hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest(), entry["sha"])
        for media, total, fats, roots, spc, marker, prefix in (
            ("2d",640,2,64,1,0xf9,0),
            ("2hd",2464,4,64,2,0xf9,0),
            ("hdd",20160, 12, 128,8,0xf8,0),
        ):
            with self.subTest(media=media):
                reserved=74 if media=="2hd" else 73
                ipl=bytearray(512)
                struct.pack_into("<HBHBHHBH",ipl,11,512,spc,reserved,2,roots,total,marker,fats)
                ipl[510:]=b"\x55\xaa"
                args=(bytes(ipl),b"I"*17408,b"D"*17051,b"C"*15957)
                opts=dict(chkdsk=b"K"*6330,syscom=b"S"*22000,formatcom=b"F"*25000,utilities=utilities)
                disk=(make_hdd(*args,**opts) if media=="hdd" else make(*args,hd=media=="2hd",**opts))[prefix:]
                root=(reserved+2*fats)*512
                start=root+roots*32
                fat=disk[reserved*512:(reserved+fats)*512]
                self.assertEqual(fat,disk[(reserved+fats)*512:root])
                entries={disk[i:i+11]:disk[i:i+32] for i in range(root,start,32) if disk[i]}
                used=set()
                for name,data in utilities:
                    entry=entries[dos_name(name)]
                    self.assertEqual(entry[11],0x20)
                    cluster,size=struct.unpack_from("<HI",entry,26)
                    self.assertEqual(size,len(data))
                    recovered=bytearray()
                    for _ in range((size+spc*512-1)//(spc*512)):
                        self.assertGreaterEqual(cluster,2)
                        self.assertNotIn(cluster,used)
                        used.add(cluster)
                        offset=start+(cluster-2)*spc*512
                        recovered.extend(disk[offset:offset+spc*512])
                        k=cluster+cluster//2
                        v=int.from_bytes(fat[k:k+2],"little")
                        cluster=v>>4 if cluster&1 else v&0xfff
                    self.assertGreaterEqual(cluster,0xff8)
                    self.assertEqual(recovered[:size],data)

    def test_duplicate_names(self):
        ipl=bytearray(512)
        struct.pack_into("<HBHBHHBH",ipl,11,512,1,73,2,64,640,0xf9,2)
        ipl[510:]=b"\x55\xaa"
        with self.assertRaisesRegex(ValueError,"Duplicate"):
            make(bytes(ipl),b"I"*17408,b"D",b"C",utilities=[("COMMAND.COM",b"x")])

if __name__=="__main__":
    unittest.main()
