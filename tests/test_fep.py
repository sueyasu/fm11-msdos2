#!/usr/bin/env python3
"""JP-4 table/queue contracts and a reference transliteration model."""
import sys
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))
from gen_romaji import mapping,generate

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
        self.assertIn(b"DB 0,0,0,0,0,0",generate())
    def test_examples(self):
        for src,dst in [("ni","に"),("na","な"),("nu","ぬ"),("ne","ね"),("no","の"),("nya","にゃ"),("nihongo","にほんご"),("gakkou","がっこう"),
                        ("kyou","きょう"),("shashin","しゃしん"),
                        ("n'a","んあ"),("kanpai","かんぱい"),
                        ("k\bsa","さ"),("xyz!","xyz!"),("n\n","ん\n")]:
            self.assertEqual(convert(src),dst)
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
        self.assertIn("CALL FEP_FEED\n        JMP FEP_NEXT",read)
    def test_source(self):
        d=(ROOT/"fm11/io/driver.asm").read_text()
        f=(ROOT/"fm11/io/fep.inc").read_text()
        self.assertIn("CALL FEP_READ",d)
        self.assertIn("CMP AL,[FEP_COUNT]",d)
        self.assertIn("MOV BYTE PTR [FEP_LEN],0",d)
        self.assertIn("FEP_QUEUE DB 12 DUP(0)",f)
        self.assertIn("CMP AL,1CH",f)
        self.assertNotIn("INT 21H",f.upper())
        self.assertNotIn("CALL FEP",d.split("LOCALISR PROC FAR")[1].split("LOCALISR ENDP")[0])
if __name__=="__main__":
    unittest.main()
