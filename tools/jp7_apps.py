"""JP-7B application test payloads (separate development image)."""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]

def app_source():
    # Exercise linker relocation, stack, DOS calls and literal SJIS output.
    return b"""STACK SEGMENT PARA STACK 'STACK'
        DB 256 DUP (?)
STACK ENDS
DATA SEGMENT PARA PUBLIC 'DATA'
MSG DB 'MASM/LINK ',95H,5CH,83H,61H,13,10,'$'
DATA ENDS
CODE SEGMENT PARA PUBLIC 'CODE'
        ASSUME CS:CODE,DS:DATA
START:
        MOV AX,DATA
        MOV DS,AX
        MOV DX,OFFSET MSG
        MOV AH,9
        INT 21H
        MOV AX,4C00H
        INT 21H
CODE ENDS
        END START
""".replace(b"\n",b"\r\n")

def app_batch():
    return b"""ECHO JP-7B: assemble interactively with MASM 1.10
ECHO Source filename: APTEST
ECHO Object filename: APRUN
ECHO Source listing: NUL
ECHO Cross-reference: NUL
MASM
IF ERRORLEVEL 1 GOTO FAIL
IF NOT EXIST APRUN.OBJ GOTO FAIL
ECHO JP-7B STEP 2: LINK
LINK APRUN.OBJ;
IF ERRORLEVEL 1 GOTO FAIL
IF NOT EXIST APRUN.EXE GOTO FAIL
ECHO JP-7B STEP 3: EXEC
APRUN.EXE
IF ERRORLEVEL 1 GOTO FAIL
ECHO JP-7B MASM/LINK PASS
GOTO DONE
:FAIL
ECHO JP-7B MASM/LINK FAIL
:DONE
ECHO JP-7B END
""".replace(b"\n",b"\r\n")

def app_files(extra=None):
    files=[(name,(ROOT/"upstream/bin"/name).read_bytes())
           for name in ("MASM.EXE","LINK.EXE")]
    files += [("APTEST.ASM",app_source()),("APTEST.BAT",app_batch())]
    if extra is not None:
        extra=Path(extra)
        if not extra.is_dir():
            raise ValueError("Application input directory missing: "+str(extra))
        for p in sorted(extra.iterdir()):
            name=p.name.upper()
            if not p.is_file() or not re.fullmatch(r"[A-Z0-9_]{1,8}\.[A-Z0-9_]{1,3}",name):
                raise ValueError("Use flat DOS 8.3 filenames: "+p.name)
            data=p.read_bytes()
            if not data:
                raise ValueError("Empty application file: "+p.name)
            files.append((name,data))
    if len({n for n,_ in files})!=len(files):
        raise ValueError("Duplicate application filename")
    return files
