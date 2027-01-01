#!/usr/bin/env python3
"""JP-4 table/queue contracts and a reference transliteration model."""
import sys
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))
from gen_romaji import mapping,generate,packed_rows

def convert(s):
    table=mapping()
    pending=""
    result=""
    for c in s.lower():
        if c in "\b\x7f":
            if pending: pending=pending[:-1]
            else: result=result[:-1]
            continue
        if pending=="n" and c=="'":
            result+="ん"
            pending=""
            continue
        if c not in "abcdefghijklmnopqrstuvwxyz":
            result+= "ん" if pending=="n" else pending
            pending=""
            result+=c
            continue
        if pending=="n" and c not in "aiueoyn":
            result+="ん"
            pending=""
        elif len(pending)==1 and pending==c and c not in "aiueon":
            result+="っ"
            pending=""
        pending+=c
        while pending:
            if pending in table:
                result+=table[pending]
                pending=""
            elif any(k.startswith(pending) for k in table):
                break
            else:
                result+=pending[0]
                pending=pending[1:]
    return result+("ん" if pending=="n" else pending)

class Fep(unittest.TestCase):
    def test_table(self):
        table=mapping()
        for key,kana in table.items():
            self.assertFalse(any(k.startswith(key) and k!=key for k in table))
            for c in kana:
                b=c.encode("shift_jis")
                self.assertEqual(b[0],0x82)
                idx=b[1]-0x9f+1
                trail=idx+0x3f
                if trail>=0x7f: trail+=1
                self.assertEqual(bytes((0x83,trail)).decode("shift_jis"),chr(ord(c)+0x60))
        self.assertTrue(generate().endswith(b"DB 0\n"))

    def test_packed_table(self):
        # Decode the exact generated assembly bytes independently, including
        # row boundaries, all four-letter keys and both kana lengths.
        import re
        data = bytes(int(n) for line in generate().decode().splitlines()
                     if line.strip().startswith("DB ")
                     for n in re.findall(r"\d+",line))
        self.assertEqual(data,b"".join(packed_rows())+b"\0")
        self.assertLessEqual(len(data),600)
        decoded={}
        pos=0
        while data[pos]:
            key=bytearray()
            while True:
                c=data[pos]
                pos+=1
                key.append(c&127)
                if c&128:
                    break
            c=data[pos]
            pos+=1
            kana=bytes((0x82,(c&127)+0x9e))
            if c&128:
                kana+=bytes((0x82,data[pos]+0x9e))
                pos+=1
            k=key.decode("ascii")
            self.assertNotIn(k,decoded)
            decoded[k]=kana.decode("shift_jis")
        self.assertEqual(pos,len(data)-1)
        self.assertEqual(list(decoded),sorted(mapping()))
        self.assertEqual(decoded,mapping())

    def test_examples(self):
        for src,dst in [("ni","に"),("na","な"),("nu","ぬ"),("ne","ね"),("no","の"),("nya","にゃ"),("nihongo","にほんご"),("gakkou","がっこう"),
                        ("kyou","きょう"),("shashin","しゃしん"),
                        ("n'a","んあ"),("kanpai","かんぱい"),
                        ("k\bsa","さ"),("xyz!","xyz!"),("n\n","ん\n")]:
            self.assertEqual(convert(src),dst)
    def test_two_modes_and_katakana(self):
        source=(ROOT/"fm11/io/fep.inc").read_text()
        screen=(ROOT/"fm11/io/fepscr.inc").read_text()
        self.assertIn("CMP BYTE PTR [FEP_MODE],2",source)
        self.assertNotIn("FEP_LABEL2",screen)
        self.assertIn("CMP AL,'q'",source)
        self.assertIn("CMP AL,'l'",source)
        self.assertIn("CALL FEP_KATA_QUEUE",source)
        for trail in range(0x9f,0xf2):
            converted=trail-0x5f
            if converted>=0x7f:
                converted+=1
            self.assertEqual(bytes((0x83,converted)).decode("shift_jis"),
                             chr(ord(bytes((0x82,trail)).decode("shift_jis"))+0x60))

    def test_fullwidth_and_symbols(self):
        import re
        source=(ROOT/"fm11/io/fep.inc").read_text()
        data=source.split("FEP_WIDE_TABLE:",1)[1].split("FEP_Z_TABLE:",1)[0]
        trails=[int(x,16) for x in re.findall(r"\b([0-9A-F]{2,3})H\b",data)]
        self.assertEqual(len(trails),95)
        decoded=[bytes((0x82 if chr(i+32).isalnum() else 0x81, trail)).decode("shift_jis")
                 for i,trail in enumerate(trails)]
        self.assertEqual("".join(decoded[0x30-32:0x39-31]),"０１２３４５６７８９")
        self.assertEqual("".join(decoded[0x41-32:0x5a-31]),"ＡＢＣＤＥＦＧＨＩＪＫＬＭＮＯＰＱＲＳＴＵＶＷＸＹＺ")
        self.assertEqual("".join(decoded[0x61-32:0x7a-31]),"ａｂｃｄｅｆｇｈｉｊｋｌｍｎｏｐｑｒｓｔｕｖｗｘｙｚ")
        for ku,ten,char in ((1,1,"　"),(4,2,"あ"),(5,2,"ア"),(16,1,"亜"),(1,33,"〜")):
            lead=(ku-1)//2+0x81
            if lead>0x9f: lead+=0x40
            trail=ten+(0x3f if ku%2 else 0x9e)
            if ku%2 and trail>=0x7f: trail+=1
            self.assertEqual(bytes((lead,trail)).decode("shift_jis"),char)
        self.assertIn("FEP_CODE_KEY PROC NEAR",source)
        self.assertIn("FEP_Z_COMMAND PROC NEAR",source)
        self.assertIn("FEP_WIDE_KEY PROC NEAR",source)

    def test_skk_reading_state(self):
        source=(ROOT/"fm11/io/fep.inc").read_text()
        screen=(ROOT/"fm11/io/fepscr.inc").read_text()
        driver=(ROOT/"fm11/io/driver.asm").read_text()
        self.assertIn("FEP_READING DB 0",source)
        self.assertIn("FEP_INPUT_UPPER:",source)
        self.assertIn("CMP AL,'x'",source)
        self.assertIn("FEP_TEXT_FEED:",source)
        self.assertIn("FEP_READING_MARK DB 10,24,10,24",screen)
        self.assertIn("MOV BYTE PTR [FEP_READING],0",driver)
        self.assertEqual(convert("nihongo"),"にほんご")
        self.assertEqual(convert("xa"),"ぁ")
        self.assertEqual(convert("Konpyu-ta-"),"こんぴゅ-た-")

    def test_okuri_state(self):
        source=(ROOT/"fm11/io/fep.inc").read_text()
        skk=(ROOT/"fm11/io/skk.inc").read_text()
        self.assertIn("FEP_OKURI_KEY DB 0",source)
        self.assertIn("CALL FEP_OKURI_AUTO",source)
        self.assertIn("MOV [SKK_KEY+BX],AL",skk)
        self.assertIn("SKK_VIEW_SUFFIX:",skk)
        self.assertIn("SKK_VIEW DB 48 DUP(0)",skk)
        for raw,stem,suffix in (("KaKu","か","く"),("YoMu","よ","む"),
                                ("TaBeru","た","べる"),("OoKii","おお","きい")):
            split=next(i for i in range(1,len(raw)) if raw[i].isupper())
            self.assertEqual(convert(raw[:split]),stem)
            self.assertEqual(convert(raw[split:]),suffix)

    def test_fifo_selector_on_every_retry(self):
        # FEP_FEED may leave SI pointing at any table row. The retry
        # loop must reselect CON, not index IRQHEAD/IRQTAIL by that SI.
        source=(ROOT/"fm11/io/fep.inc").read_text()
        read=source.split("FEP_READ PROC NEAR",1)[1].split("FEP_READ ENDP",1)[0]
        retry=read.split("FEP_NEXT:",1)[1].split("FEP_POLL:",1)[0]
        instructions=[line.split(";",1)[0].strip() for line in retry.splitlines()]
        instructions=[line for line in instructions if line]
        i=instructions.index("CALL FIFOGET")
        self.assertEqual(instructions[i-1],"XOR SI,SI")
        self.assertIn("CALL FEP_INPUT\n        JMP FEP_NEXT",read)
    def test_preview_and_punctuation(self):
        f=(ROOT/"fm11/io/fep.inc").read_text()
        s=(ROOT/"fm11/io/fepscr.inc").read_text()
        d=(ROOT/"fm11/io/driver.asm").read_text()
        for key,trail in [(",",0x41),(".",0x42),("-",0x5b),("[",0x75),("]",0x76)]:
            self.assertEqual(bytes((0x81,trail)).decode("shift_jis"),
                             {",":"、",".":"。","-":"ー","[":"「","]":"」"}[key])
            self.assertIn(f"CMP AL,'{key}'",f)
        self.assertIn("FEP_EDIT_DATA DB 56 DUP(0)",s)
        self.assertIn("MOV AX,0009H",s)
        self.assertIn("CALL FEP_STATUS_NOTE\n        CALL JP_OUT",(ROOT/"fm11/io/ansi.inc").read_text())
        self.assertIn("FEP_EMPTY:\n        STC",f)
    def test_composition_contract(self):
        f=(ROOT/"fm11/io/fep.inc").read_text()
        d=(ROOT/"fm11/io/driver.asm").read_text()
        self.assertIn("FEP_COMP DB 48 DUP(0)",f)
        self.assertIn("CMP AL,24",f)
        self.assertIn("CALL FEP_COMMIT_PREFIX",f)
        self.assertIn("CALL FEP_ABSORB",f)
        self.assertIn("CALL FEP_DISCARD",f)
        self.assertIn("MOV BYTE PTR [FEP_COMP_LEN],0",d)
        # Capacity includes the maximum per-key output and a following control.
        self.assertGreaterEqual(64,46+8+1)
    def test_status_line(self):
        s=(ROOT/"fm11/io/fepscr.inc").read_text()
        p=(ROOT/"tools/patch_japanese.py").read_text()
        h=(ROOT/"fm11/io/hardware.asm").read_text()
        self.assertIn("FEP_REGION DB 7,80,25,0,24,0,0",s)
        boot=s.split("FEP_BOOT_STATUS PROC FAR",1)[1].split("FEP_BOOT_STATUS ENDP",1)[0]
        self.assertLess(boot.index("MOV [FEP_BOOT_POS],AX"),boot.index("MOV AX,0001H"))
        self.assertIn("INC DX\n        IN AL,DX\n        OR AL,AL",boot)
        self.assertIn("MOV AX,[FEP_BOOT_POS]\n        CALL FEP_RESTORE_POS",boot)
        draw=s.split("FEP_STATUS_DRAW PROC NEAR",1)[1].split("FEP_STATUS_DRAW ENDP",1)[0]
        self.assertLess(draw.index("MOV [FEP_DRAW_POS],AX"),draw.index("MOV AX,000DH"))
        restore=draw.split("FEP_DRAW_RESTORE:",1)[1]
        self.assertIn("MOV AX,[FEP_DRAW_POS]\n        CALL FEP_RESTORE_POS",restore)
        self.assertLess(restore.index("MOV AX,0303H"),restore.index("CALL FEP_RESTORE_POS"))
        pos=s.split("FEP_RESTORE_POS PROC NEAR",1)[1].split("FEP_RESTORE_POS ENDP",1)[0]
        self.assertIn("MOV BX,AX",pos)
        self.assertLess(pos.index("MOV AL,12H"),pos.index("MOV AL,BH"))
        self.assertLess(pos.index("MOV AL,BH"),pos.index("MOV AL,BL"))
        self.assertIn("FEP_STATUS DB 1",s)
        self.assertIn("FEP_CAND_COUNT DB 43,24,53,24,7,11",s)
        self.assertIn("FEP_DICT_FIELD DB 66,24,79,24,7,14",s)
        for guide in ("Ctrl+", "Space:Conv", "Enter:OK", "Sp ^P Ent", "Esc:Del"):
            self.assertNotIn(guide,s)
        self.assertNotIn("FEP_CURSOR PROC",s)
        self.assertIn("FEP_BLUE DB 1,0,0,0,1,80H,2,7FH,1,8FH,2",s)
        self.assertIn("CALL FEP_BOOT_STATUS",p)
        self.assertIn("FEPSTATUS",p)
        self.assertIn("jp_block_cmds db 0x01,0x07,0x0d,0x15,0x08,0x09,0",h)
    def test_source(self):
        d=(ROOT/"fm11/io/driver.asm").read_text()
        f=(ROOT/"fm11/io/fep.inc").read_text()
        self.assertIn("CALL FEP_READ",d)
        self.assertIn("CMP AL,[FEP_COUNT]",d)
        self.assertIn("MOV BYTE PTR [FEP_LEN],0",d)
        self.assertIn("FEP_QUEUE DB 64 DUP(0)",f)
        self.assertIn("CMP AL,1CH",f)
        self.assertNotIn("INT 21H",f.upper())
        self.assertNotIn("CALL FEP",d.split("LOCALISR PROC FAR")[1].split("LOCALISR ENDP")[0])
if __name__=="__main__":
    unittest.main()
