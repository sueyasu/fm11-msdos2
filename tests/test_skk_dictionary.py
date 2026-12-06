#!/usr/bin/env python3
import sys
import struct
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))
from mk_skk_dictionary import parse, encode, lookup, reading, candidate, decode_page

class SKK(unittest.TestCase):
    def test_parse(self):
        raw=(";; okuri-ari entries.\n"
             "かk /書/\n;; okuri-nasi entries.\n"
             "かんじ /漢字;note/感じ/漢字/abc/\n"
             "にほんご /日本語/\n"
             "かんじ /幹事/\n").encode("euc_jp")
        entries=parse(raw)
        self.assertEqual(entries[reading("かんじ")],
                         [candidate(x) for x in ("漢字","感じ","幹事")])
        self.assertNotIn(reading("か"),entries)
        data=encode(entries)
        self.assertEqual(lookup(data,reading("にほんご")),[candidate("日本語")])
        self.assertEqual(lookup(data,reading("ない")),[])

    def test_multiple_pages(self):
        entries={bytes((a,b)):[candidate("漢字"),candidate("感じ")]
                 for a in range(1,25) for b in range(1,25)}
        data=encode(entries)
        self.assertGreater(len(data),1024)
        for key,value in entries.items():
            self.assertEqual(lookup(data,key),value)
        self.assertEqual(lookup(data,b"\x53"),[])
        self.assertEqual(lookup(data,b"\x01"),[])

    def test_limits(self):
        self.assertIsNone(reading("abc"))
        self.assertIsNone(reading("あ"*13))
        self.assertIsNone(candidate("abc"))
        self.assertIsNone(candidate("漢"*13))
        data=encode({reading("あ"):[candidate("亜")]})
        leaf=bytearray(data[512:1024])
        leaf[2]=13
        with self.assertRaises(ValueError):
            list(decode_page(leaf))
        leaf=bytearray(data[512:1024])
        leaf[5]=25
        with self.assertRaises(ValueError):
            list(decode_page(leaf))

    def test_guest_contract(self):
        s=(ROOT/"fm11/io/skk.inc").read_text()
        f=(ROOT/"fm11/io/fep.inc").read_text()
        d=(ROOT/"fm11/io/driver.asm").read_text()
        self.assertIn("SKK_TAGS DW 64 DUP(0FFFFH)",s)
        self.assertIn("SKK_CANDIDATES DB 200 DUP(0)",s)
        self.assertIn("CALL DWORD PTR CS:[HWREADRUN]",s)
        self.assertIn("CALL SKK_FAT_NEXT",s)
        self.assertIn("CALL SKK_CACHE_RESET",d)
        self.assertIn("CALL SKK_LOOKUP",f)
        self.assertIn("CALL SKK_ACCEPT",f)
        self.assertNotIn("INT 21H",s.upper())
if __name__=="__main__":
    unittest.main()
