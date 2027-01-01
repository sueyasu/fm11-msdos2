#!/usr/bin/env python3
import struct
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
from verify_images import GEOMETRY, FILES, verify_volume, decode_d88
from mk_boot_floppy import make, make_hdd, d88

class VerifyImagesTests(unittest.TestCase):
    def fixture(self, media):
        total, fs, roots, spc, marker, prefix = GEOMETRY[media]
        ipl = bytearray(512)
        struct.pack_into("<HBHBHHBH", ipl, 11, 512,spc,74 if media=="2hd" else 73,2,roots,total,marker,fs)
        ipl[510:] = bytes((0x55,0xaa))
        files = {name: name.encode()*100 for name in FILES}
        files["IO.SYS"] = b"I"*17408
        files["FDISK.COM"] = b"F"*4877
        args = [bytes(ipl)] + [files[name] for name in FILES[:3]]
        opts = dict(chkdsk=files["CHKDSK.COM"],syscom=files["SYS.COM"],
                    formatcom=files["FORMAT.COM"],
                    utilities=[(n,files[n]) for n in (*FILES[6:], "FDISK.COM")])
        raw = make_hdd(*args,**opts) if media=="hdd" else make(*args,hd=media=="2hd",**opts)
        return raw, bytes(ipl), files

    def test_release_image_names(self):
        from mk_jp_fixture import image_stem
        for media in GEOMETRY:
            self.assertEqual(image_stem(media), "fm11_msdos2_"+media)
            self.assertEqual(image_stem(media, skk=True), "fm11_msdos2_ja_"+media)

    def test_all_media(self):
        for media in GEOMETRY:
            with self.subTest(media=media):
                raw,ipl,files = self.fixture(media)
                verify_volume(raw,media,ipl,files)
                if media!="hdd":
                    self.assertEqual(decode_d88(d88(raw,media=="2hd"),media=="2hd"),raw)

    def test_fdisk_required(self):
        raw,ipl,files = self.fixture("2d")
        missing = dict(files)
        del missing["FDISK.COM"]
        with self.assertRaisesRegex(ValueError, "unexpected/duplicate file: FDISK.COM"):
            verify_volume(raw,"2d",ipl,missing)
        wrong = dict(files, **{"FDISK.COM": b"X"*4877})
        with self.assertRaisesRegex(ValueError, "file payload: FDISK.COM"):
            verify_volume(raw,"2d",ipl,wrong)

    def test_damage(self):
        raw,ipl,files = self.fixture("2d")
        for offset in (11,512,73*512+4,77*512+11,81*512):
            bad = bytearray(raw)
            bad[offset] ^= 1
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                verify_volume(bad,"2d",ipl,files)
        image = bytearray(d88(raw))
        image[0x2b0+2] ^= 1
        with self.assertRaises(ValueError):
            decode_d88(image,False)

if __name__=="__main__":
    unittest.main()
