#!/usr/bin/env python3
import sys
import struct
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))
from mk_skk_dictionary import parse, encode, lookup, reading, candidate, decode_page, decode_entries, diagnostic_candidates, split_dictionary, decode_values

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

    def test_okuri_ari(self):
        from mk_skk_dictionary import okuri_key, skk_single
        raw=(";; okuri-ari entries.\n"
             "かk /書/描/[く/書/隠/]/\n"
             "よm /読/詠/\n"
             ";; okuri-nasi entries.\n"
             "か /蚊/\n").encode("euc_jp")
        entries=parse(raw, include_okuri=True)
        key=okuri_key("かk")
        self.assertEqual(key,reading("か")+bytes((0x8a,)))
        self.assertEqual(entries[key],[candidate("書"),candidate("描")])
        data=encode(entries)
        self.assertEqual(decode_entries(data),entries)
        self.assertEqual(lookup(data,key),[candidate("書"),candidate("描")])
        self.assertEqual(lookup(data,reading("か")),[candidate("蚊")])
        self.assertNotIn(key,skk_single(raw))
        self.assertIsNone(okuri_key("あ"*12+"k"))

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
        leaf[7]=0xff
        leaf[8]=0xff
        with self.assertRaises(ValueError):
            list(decode_page(leaf))

    def test_large_candidate_list(self):
        values=diagnostic_candidates()
        key=reading("てすと")
        entries={key:values,reading("あ"):[candidate("亜")]}
        data=encode(entries)
        self.assertEqual(decode_entries(data),entries)
        self.assertEqual(lookup(data,key),values)
        count,stream=split_dictionary(data)
        record=next(r for i in range(1,count+1)
                    for r in decode_page(data[i*512:(i+1)*512]) if r[0]==key)
        _,n,start,end=record
        self.assertEqual(n,300)
        p=end
        for expected in reversed(values):
            size=stream[p-1]
            p-=size+2
            self.assertEqual(stream[p+1:p+1+size],expected)
            self.assertEqual(stream[p],size)
        self.assertEqual(p,start)
        damaged=bytearray(stream)
        damaged[end-1]^=1
        with self.assertRaises(ValueError):
            decode_values(damaged,n,start,end)

    def test_record_crosses_sector(self):
        # 127 four-byte records and a six-byte record beginning at 508.
        values=diagnostic_candidates()[:127]+[candidate("漢字")]
        key=reading("てすと")
        data=encode({key:values})
        count,stream=split_dictionary(data)
        self.assertEqual(stream[508],4)
        self.assertEqual(stream[513],4)
        self.assertEqual(lookup(data,key),values)

    def test_ordered_dictionary_candidates(self):
        key=reading("かんじ")
        a=encode({key:[candidate("漢字"),candidate("感じ"),candidate("幹事")]})
        b=encode({key:[candidate("漢字"),candidate("監事")]})
        missing=encode({reading("こう"):[candidate("工")]})
        values=[(name,i+1,len(items),value.decode("shift_jis"))
                for name,data in (("A:SKK.DIC",a),("B:OTHER.DIC",missing),("I:KANJI.DIC",b))
                for items in [lookup(data,key)]
                for i,value in enumerate(items)]
        self.assertEqual(values,[("A:SKK.DIC",1,3,"漢字"),
                                 ("A:SKK.DIC",2,3,"感じ"),
                                 ("A:SKK.DIC",3,3,"幹事"),
                                 ("I:KANJI.DIC",1,2,"漢字"),
                                 ("I:KANJI.DIC",2,2,"監事")])
        self.assertEqual(list(reversed(values))[0],("I:KANJI.DIC",2,2,"監事"))

    def test_image_dictionary_config(self):
        from mk_jp_fixture import dictionary_config
        for media,drive in (("2d","A"),("2hd","E"),("hdd","I")):
            self.assertEqual(dictionary_config(media, False),
                             b"FEPDICT=?:SKK.DIC\r\n")
            self.assertEqual(dictionary_config(media, True),
                             b"FEPDICT=?:SKK.DIC,?:KANJI.DIC\r\n")

    def test_real_image_dictionary_policy(self):
        from mk_jp_fixture import dictionary_config, packaged_word_dictionary
        for media,drive in (("2d","A"),("2hd","E"),("hdd","I")):
            word = packaged_word_dictionary(media, True)
            self.assertEqual(word, media=="hdd")
            expected = ("?:SKK.DIC," if word else "") + "?:KANJI.DIC"
            self.assertEqual(dictionary_config(media, True, word=word),
                             f"FEPDICT={expected}\r\n".encode("ascii"))
            self.assertTrue(packaged_word_dictionary(media, False))
        with self.assertRaises(ValueError):
            dictionary_config("2d", False, word=False)

    def test_dictionary_floppies(self):
        from mk_skk_floppy import (capacity, make_floppy, verify_floppy,
                                   ranked_entries, fit_dictionary, layout)
        from mk_boot_floppy import d88
        from verify_images import decode_d88
        from mk_skk_dictionary import okuri_key
        s={reading("かんじ"):[candidate("漢字")]}
        m={reading("にほんご"):[candidate("日本語")]}
        l={**s,**m,okuri_key("かk"):[candidate("書")]}
        ranked=ranked_entries(s,m,l)
        self.assertEqual(ranked[0][0],reading("かんじ"))
        self.assertEqual(ranked[1][0],reading("にほんご"))
        data,count=fit_dictionary(ranked,1536)
        self.assertEqual(count,3)
        self.assertEqual(decode_entries(data),l)
        for media,expected in (("2d",286208),("2hd",1217536)):
            self.assertEqual(capacity(media),expected)
            raw=make_floppy(media,data)
            verify_floppy(media,raw,data)
            self.assertEqual(decode_d88(d88(raw,media=="2hd"),media=="2hd"),raw)
            broken=bytearray(raw)
            prefix=layout(media)[4]
            root=layout(media)[5]
            broken[prefix+root*512+32]=ord("X")
            with self.assertRaises(ValueError):
                verify_floppy(media,broken,data)
        many=ranked_entries({}, {}, {
            bytes((a,b)):[candidate("漢字"),candidate("感じ")]
            for a in range(1,25) for b in range(1,25)})
        data,count=fit_dictionary(many,4096)
        self.assertLessEqual(len(data),4096)
        self.assertLess(count,len(many))
        self.assertEqual(decode_entries(data),dict(many[:count]))

    def test_release_excludes_development_files(self):
        import tempfile
        from mk_jp_fixture import development_files
        from verify_images import FILES, japanese_file_names
        with tempfile.TemporaryDirectory() as tmp:
            system=Path(tmp)
            # Release cannot depend on JPAPI or old fixture files.
            self.assertEqual(development_files(system,release=True),[])
            self.assertEqual(japanese_file_names(skk=True),FILES)
            (system/"JPAPI.COM").write_bytes(b"test")
            names={name for name,_ in development_files(system,release=False)}
            self.assertEqual(names,set(japanese_file_names())-set(FILES))
            self.assertEqual(set(japanese_file_names(compat=True))-set(FILES),
                             names|{"JP7.COM"})
            self.assertEqual(development_files(system,release=True),[])

    def test_cache_unit_tags(self):
        def tag(unit,lba):
            return lba if unit==8 else 0x8000 | (unit<<12) | lba
        tags={tag(unit,lba) for unit in range(9)
              for lba in range(20160 if unit==8 else 2464 if unit>=4 else 640)}
        self.assertEqual(len(tags),20160+4*2464+4*640)
        self.assertNotIn(0xffff,tags)
        for unit in range(8):
            self.assertEqual(tag(unit,0)&0xf000,0x8000|(unit<<12))
            self.assertEqual(tag(unit,2463)&0xf000,0x8000|(unit<<12))
        self.assertLess(tag(8,20159),0x8000)

    def test_verified_contiguous_run(self):
        # Model the guest's run extension and backward direct mapping.
        chain=[2,3,4,9,10,11,12,20,21]
        start=last=0
        first=chain[0]
        for i in range(1,len(chain)):
            if chain[i]!=chain[i-1]+1:
                start=i
                first=chain[i]
            last=i
            for j in range(start,last+1):
                self.assertEqual(first+j-start,chain[j])

    def test_reserved_sectors_follow_native_bpb(self):
        # The 2HD MFM volume reserves 74 sectors; 2D/HDD still use 73.
        # Both root lookup and the two halves of a straddling FAT12 entry
        # must use the BPB's reserved-sector count.
        from mk_boot_floppy import make_volume
        from boot_layout import IO_SIZE
        src=(ROOT/"fm11/io/skk.inc").read_text()
        opening=src.split("SKK_OPEN PROC NEAR",1)[1].split("SKK_OPEN ENDP",1)[0]
        fat_next=src.split("SKK_FAT_NEXT PROC NEAR",1)[1].split("SKK_FAT_NEXT ENDP",1)[0]
        self.assertIn("MOV AX,[SI+3]\n        MOV [SKK_RESERVED],AX",opening)
        self.assertIn("SHL AX,1\n        ADD AX,[SKK_RESERVED]",opening)
        self.assertIn("ADD AX,[SKK_RESERVED]",fat_next)
        self.assertIn("ADD BX,[SKK_RESERVED]",fat_next)
        self.assertNotRegex(opening+fat_next,r"ADD (?:AX|BX),73\b")
        for total,spc,reserved,fats,roots,marker in (
            (640,1,73,2,64,0xf9),
            (2464,2,74,4,64,0xf9),
            (20160,8,73,12,128,0xf8),
        ):
            with self.subTest(reserved=reserved,spc=spc):
                ipl=bytearray(512)
                struct.pack_into("<HBHBHHBH",ipl,11,512,spc,reserved,2,roots,total,marker,fats)
                ipl[510:]=b"\x55\xaa"
                block=spc*512
                io=b"I"*IO_SIZE
                dos=b"D"*1024
                cmd=b"C"*512
                first=2+sum((len(f)+block-1)//block for f in (io,dos,cmd))
                # Cluster 341 has FAT12 offset 511, straddling a sector.
                payload=encode({reading("かんじ"):[candidate("漢字")]})
                raw=make_volume(bytes(ipl),io,dos,cmd,total,fats,roots,spc,marker,
                                utilities=[("PAD.BIN",b"P"*((341-first)*block)),
                                           ("KANJI.DIC",payload)],
                                boot_sectors=reserved-72)
                fat_start=struct.unpack_from("<H",raw,14)[0]
                root=fat_start+2*fats
                entry=root*512+4*32
                self.assertEqual(raw[entry:entry+11],b"KANJI   DIC")
                self.assertEqual(struct.unpack_from("<H",raw,entry+26)[0],341)
                fat_offset=fat_start*512+511
                expected=342 if len(payload)>block else 0xfff
                self.assertEqual(int.from_bytes(raw[fat_offset:fat_offset+2],"little")>>4,expected)
                data=(root+roots//16+(341-2)*spc)*512
                self.assertEqual(raw[data:data+len(payload)],payload)

    def test_guest_contract(self):
        s=(ROOT/"fm11/io/skk.inc").read_text()
        f=(ROOT/"fm11/io/fep.inc").read_text()
        d=(ROOT/"fm11/io/driver.asm").read_text()
        self.assertIn("SKK_TAGS DW 64 DUP(0FFFFH)",s)
        self.assertIn("SKK_COUNT DW 0",s)
        self.assertIn("SKK_INDEX DW 0",s)
        self.assertIn("SKK_VALUE DB 24 DUP(0)",s)
        self.assertIn("CALL SKK_MOVE",f)
        # SKK uses the same volume-relative LBA path as DOS, including HDD partitions.
        sector=s.split("SKK_SECTOR PROC NEAR",1)[1].split("SKK_SECTOR ENDP",1)[0]
        self.assertIn("CALL VOLREAD",sector)
        self.assertNotIn("CALL DWORD PTR CS:[HWREADRUN]",sector)
        self.assertNotIn("SHL AX,1",sector)
        volread=d.split("VOLREAD PROC NEAR",1)[1].split("VOLREAD ENDP",1)[0]
        self.assertIn("CALL VOLIO",volread)
        volio=d.split("VOLIO PROC NEAR",1)[1].split("VOLIO ENDP",1)[0]
        self.assertIn("CALL DWORD PTR CS:[HWREADRUN]",volio)
        self.assertIn("CALL DWORD PTR CS:[HWRAWREAD]",volio)
        self.assertIn("CMP BYTE PTR [HPABSENT+BX-16],0",volio)
        self.assertIn("CMP CX,BX",volio)
        self.assertIn("ADD AX,[HPBASE+BX]",volio)
        self.assertIn("ADC SI,[HPBASE+BX+2]",volio)
        self.assertIn("CALL SKK_FAT_NEXT",s)
        self.assertIn("CALL SKK_CACHE_UNIT",d)
        self.assertIn("CMP DL,[SKK_UNIT]",s)
        self.assertIn("OR DX,8000H",s)
        self.assertIn("CMP SI,[SKK_TAGS+BX]",s)
        self.assertIn("SKK_RUN_LAST DW 0",s)
        self.assertIn("SKK_BYTE_PAGE DW 0FFFFH",s)
        self.assertIn("MOV DL,[SKK_UNIT]",s)
        self.assertIn("MOV BL,[SKK_UNIT]",s)
        self.assertIn("FEP_SET_DICT PROC FAR",s)
        self.assertIn("SKK_LIST_N DB 1",s)
        self.assertNotIn("SKK_CHECK_DUP",s)
        self.assertNotIn("SKK_ENUMERATE",s)
        self.assertIn("SKK_MOVE_LOCAL:",s)
        self.assertIn("SKK_TRY_SLOT:",s)
        self.assertIn("SKK_TRIES DB 0",s)
        screen=(ROOT/"fm11/io/fepscr.inc").read_text()
        self.assertIn("CALL FEP_DICT_NAME",screen)
        self.assertIn("MOV AL,[SKK_UNIT]",screen)
        self.assertIn("MOV AL,[SKK_NAME+BX]",screen)
        self.assertIn("FEP_CAND_COUNT+6",screen)
        self.assertIn("FEP_CAND_COUNT+12",screen)
        self.assertIn("FEP_DICT_FIELD DB 66,24,79,24,7,14",screen)
        self.assertIn("CALL SKK_LOOKUP",f)
        self.assertIn("CALL SKK_ACCEPT",f)
        self.assertNotIn("INT 21H",s.upper())
if __name__=="__main__":
    unittest.main()
