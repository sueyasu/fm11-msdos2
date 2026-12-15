#!/usr/bin/env python3
"""JP-2 source contracts and independent Shift-JIS conversion oracle."""
import sys
import unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))
from mk_jp_fixture import fixture

def jis(lead, trail):
    row = (lead-(0x81 if lead<0xe0 else 0xc1))*2+0x21
    if trail>=0x9f:
        return row+1, trail-0x7e
    return row, trail-(0x20 if trail>0x7f else 0x1f)

class JapaneseConsole(unittest.TestCase):
    def test_conversion(self):
        for lead in (*range(0x81,0xa0),*range(0xe0,0xf0)):
            for trail in range(0x40,0xfd):
                if trail==0x7f:
                    continue
                try:
                    char = bytes((lead,trail)).decode("shift_jis")
                    expected = char.encode("iso2022_jp")
                except UnicodeError:
                    continue
                self.assertEqual(bytes(jis(lead,trail)),expected[3:5])
        self.assertEqual(jis(0x95,0x5c),(0x49,0x3d))
    def test_fixture(self):
        data=fixture()
        self.assertIn(bytes((0x95,0x5c)),data)
        self.assertIn("ｶﾀｶﾅ".encode("shift_jis"),data)
        self.assertEqual(len(data.splitlines()[1][:79]),79)
    def test_ansi_contract(self):
        ansi=(ROOT/"fm11/io/ansi.inc").read_text()
        self.assertIn("ANSI_P DB 8 DUP(0)",ansi)
        self.assertIn("CMP BYTE PTR [JP_LEAD],0",ansi)
        self.assertIn("ANSI_RECT DB 7,20H,0,0,0,0,0,0,0,0,0EH",ansi)
        self.assertIn("MOV DX,0FC8AH",ansi)
        self.assertIn("ANSI_NATIVE DB 0",ansi)
        self.assertNotIn("INT 21H",ansi.upper())
        from mk_jp_fixture import ansi_fixture
        data=ansi_fixture()
        self.assertIn(b"\x1b[2J",data)
        self.assertIn("日本語".encode("shift_jis"),data)
        self.assertIn(b"\x1b[31m",data)

    def test_ansi_extended(self):
        ansi=(ROOT/"fm11/io/ansi.inc").read_text()
        driver=(ROOT/"fm11/io/driver.asm").read_text()
        self.assertIn("ANSI_REPLY DB 16 DUP(0)",ansi)
        self.assertIn("ANSI_DEC_VALID DB 0",ansi)
        self.assertIn("ANSI_CURSOR_VIS PROC NEAR",ansi)
        self.assertIn("OR BYTE PTR [ANSI_ATTR],20H",ansi)
        self.assertIn("OR BYTE PTR [ANSI_ATTR],8",ansi)
        peek=driver.split("PEEKKEY PROC NEAR",1)[1].split("PEEKKEY ENDP",1)[0]
        self.assertLess(peek.index("CALL ANSI_REPLY_GET"),peek.index("CALL FEP_READ"))
        wait=driver.split("WAITFIFO PROC NEAR",1)[1].split("WAITFIFO ENDP",1)[0]
        self.assertLess(wait.index("CMP AL,[ANSI_REPLY_N]"),wait.index("DB 087H"))
        for row in range(1,26):
            for col in range(1,81):
                reply=f"\x1b[{row};{col}R".encode("ascii")
                self.assertLessEqual(len(reply),8)

    def test_source(self):
        source=(ROOT/"fm11/io/jpcon.inc").read_text()
        self.assertIn("JP_RECT DB 0,0,0,0,7,4,47H,0,7,0",source)
        self.assertIn("MOV AX,0009H",source)
        self.assertIn("OR AL,40H",source)
        self.assertIn("CALL FEP_RESTORE_POS",source)
        self.assertNotIn("MOV AL,34H",source)
        self.assertIn("MOV AX,050EH",source)
        self.assertIn("MOV AX,0D0EH",source)
        self.assertIn("MOV AX,000AH",source)
        self.assertIn("CMP AH,79",source)
        self.assertIn("MOV AX,0E0FH",source)
        self.assertIn("JP_GEOMETRY DB 7,80,25,0,25,0,1",source)
        self.assertIn("MOV AX,080EH",source)
        self.assertIn("MOV SI,OFFSET JP_GEOMETRY",source)
        self.assertNotIn("MOV AL,37H",source)
        driver=(ROOT/"fm11/io/driver.asm").read_text()
        # Check the Japanese CON branch, not the exact adjacency of
        # conditional assembly and JP_OUT (FEP hooks may precede it).
        branch=driver.split("JLOCAL17:",1)[1].split("CWSERIAL:",1)[0]
        self.assertIn("CALL ANSI_OUT",branch)
        ansi=(ROOT/"fm11/io/ansi.inc").read_text()
        japanese=ansi.split("ANSI_RAW:",1)[1].split("ELSE",1)[0]
        self.assertIn("CALL JP_OUT",japanese)
        self.assertNotIn("CALL DWORD PTR CS:[HWOUT]",japanese)
        self.assertIn("CALL DWORD PTR CS:[HWOUT]",ansi.split("ANSI_RAW:",1)[1].split("ELSE",1)[1])
        self.assertLess(japanese.index("CALL FEP_STATUS_NOTE"),japanese.index("CALL JP_OUT"))
        self.assertIn("CWSERIAL:\n        CALL DWORD PTR CS:[SOUT]",driver)
if __name__=="__main__":
    unittest.main()
