#!/usr/bin/env python3
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from compare_kanji import mozc_entries, kanjidic_entries, statistics
from mk_skk_dictionary import reading, encode, decode_entries, skk_single, LEVELS

class Kanji(unittest.TestCase):
    def test_levels(self):
        self.assertEqual(sum(l==1 for l,r in LEVELS.values()),2965)
        self.assertEqual(sum(l==2 for l,r in LEVELS.values()),3390)
    def test_mozc(self):
        entries=mozc_entries("こう\t校工校Ａ\nかん\t漢\n".encode())
        self.assertEqual([v.decode("shift_jis") for v in entries[reading("こう")]],["校","工"])
        self.assertEqual(decode_entries(encode(entries)),entries)
        self.assertEqual(statistics(entries,encode(entries))["pairs"],3)
    def test_skk(self):
        entries=skk_single(";; okuri-nasi entries.\nかん /漢/漢字/感/\n".encode("euc_jp"))
        self.assertEqual([v.decode("shift_jis") for v in entries[reading("かん")]],["漢","感"])
        self.assertEqual(decode_entries(encode(entries)),entries)
    def test_kanjidic(self):
        raw="""<kanjidic2><header><date_of_creation>2026-01-01</date_of_creation></header>
        <character><literal>校</literal><misc><freq>2</freq></misc>
        <reading_meaning><rmgroup><reading r_type="ja_on">コウ</reading></rmgroup></reading_meaning></character>
        <character><literal>工</literal><misc><freq>1</freq></misc>
        <reading_meaning><rmgroup><reading r_type="ja_on">コウ</reading><reading r_type="ja_kun">たく.み</reading></rmgroup></reading_meaning></character>
        </kanjidic2>""".encode()
        entries,date=kanjidic_entries(raw)
        self.assertEqual(date,"2026-01-01")
        self.assertEqual([v.decode("shift_jis") for v in entries[reading("こう")]],["工","校"])
        self.assertIn(reading("たく"),entries)
if __name__=="__main__":
    unittest.main()
