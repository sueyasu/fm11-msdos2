"""JP-3 build-time adaptations for the official generic DOS 2.11 sources."""
from pathlib import Path

def patch_japanese(work, edit):
    edit(work/"STDSW.ASM", rb"^HIGHMEM[ \t]+EQU[^\n]*$", rb"\g<0>\nKANJI EQU TRUE")
    edit(work/"COMSW.ASM", rb"^(KANJI[ \t]+EQU[ \t]+)false\b", rb"\1TRUE")
    # DOSMES has its own switch despite including STDSW.
    edit(work/"DOSMES.ASM", rb"^KANJI[ \t]+EQU[ \t]+FALSE[ \t]*\n", b"")
    for name in ("MISC", "DIRCALL", "DEV", "XENIX", "XENIX2"):
        edit(work/(name+".ASM"), rb"^(Kanji[ \t]+equ[ \t]+)0\b", rb"\g<1>0FFFFH")
    # FCB.ASM receives STDSW through STDFCB; its own fallback stays guarded.
    for name in ("FCB", "TCODE2"):
        edit(work/(name+".ASM"), rb"^([ \t]*CMP[ \t]+AL,)0FCH\b", rb"\g<1>0EFH")
    # Direct CALL in DIRCALL lacks an external declaration in the snapshot.
    # The invoke macro declares TESTKANJ in pass two.
    edit(work/"DIRCALL.ASM", rb"^([ \t]*)CALL([ \t]+TestKanj\b)", rb"\1invoke\2", count=2)
    # Do not treat a truncated DBCS lead followed by NUL as a valid path.
    edit(work/"XENIX.ASM", rb"^([ \t]*JZ[ \t]+NOTKANJ6[^\n]*\n)([ \t]*INC[ \t]+SI)", rb"\1        CMP BYTE PTR [SI],0\n        JZ validate_malformed\n\2")
    # FCB parser must consume the entire pair even if the 8/3-byte
    # destination field is full; never parse its trail as a separator.
    edit(work/"FCB.ASM", rb"^[ \t]*JCXZ[ \t]+MUSTGETWORD[ \t]*\n", b"        JCXZ JP_SKIP_FULL\n        JMP SHORT JP_HAVE_SPACE\nJP_SKIP_FULL:\n        CALL TESTKANJ\n        JZ MUSTGETWORD\n        CMP BYTE PTR [SI],0\n        JZ MUSTGETWORD\n        INC SI\n        JMP MUSTGETWORD\nJP_HAVE_SPACE:\n")
    edit(work/"FCB.ASM", rb"^(BNDERR:[^\n]*\n)([ \t]*MOV[ \t]+BYTE PTR ES:\[DI-1\],\" \"[^\n]*\n)", rb"\1\2        CMP BYTE PTR [SI],0\n        JZ MUSTGETWORD\n        INC SI\n")
    # Avoid reading past NUL when a lead is the last input byte.
    edit(work/"FCB.ASM", rb"^([ \t]*JZ[ \t]+NOTDUAL3[^\n]*\n)([ \t]*JCXZ[ \t]+BNDERR[^\n]*\n)", rb"\1        CMP BYTE PTR [SI],0\n        JZ JP_TRUNCATED\n\2")
    edit(work/"FCB.ASM", rb"^NOTDUAL3:", b"        JMP SHORT NOTDUAL3\nJP_TRUNCATED:\n        MOV BYTE PTR ES:[DI-1],' '\n        JMP MUSTGETWORD\nNOTDUAL3:")
    # Generic line input: consume and validate a pair before storing it,
    # and erase two cells/bytes when backspacing a complete pair.
    # Template editing of DBCS is deliberately guarded until full support.
    edit(work/"STRIN.ASM", rb"^GOTCH:\n", b"GOTCH:\n        invoke TESTKANJ\n        JZ JP_SINGLE\n        JMP JP_PAIR\nJP_SINGLE:\n")
    edit(work/"STRIN.ASM", rb"^([ \t]*entry[ \t]+BACKSP[ \t]*\n)", rb"\1        CALL JP_LAST_WIDTH\n        CMP AL,2\n        JNE JP_BACK_SINGLE\n        CALL BACKUP\n        CALL BACKUP\n        JMP GETCH\nJP_BACK_SINGLE:\n")
    # Prevent byte-wise template operations from splitting Japanese
    # characters. Japanese line input starts without a reusable template.
    edit(work/"STRIN.ASM", rb"^EDITON:\n", b"EDITON:\n        CALL JP_CHECK_TEMPLATE\n")
    edit(work/"STRIN.ASM", rb"^([ \t]*MOV[ \t]+BL,DH[^\n]*\n)", rb"\1        CALL JP_CHECK_TEMPLATE\n")
    # Long jumps avoid 8086 short conditional branch range failures.
    # The helper follows the procedure, still within STDIO CODE.
    edit(work/"STRIN.ASM", rb"^\$STD_CON_STRING_INPUT[ \t]+ENDP$", rb"\g<0>" + b"\n" + (Path(__file__).resolve().parents[1]/"fm11/io/jpedit.inc").read_bytes())

def patch_sysinit(work, edit):
    edit(work/"SYSINIT.ASM", rb"^(KANJI[ \t]+EQU[ \t]+)FALSE\b", rb"\1TRUE")
    edit(work/"SYSINIT.ASM", rb"^([ \t]*CMP[ \t]+AL,)0FCH\b", rb"\g<1>0EFH")

    # SYSINIT is relocated; call a resident far entry rather than addressing
    # its own discarded copy of a driver variable.
    edit(work/"SYSINIT.ASM", rb"^([ \t]*EXTRN[ \t]+RE_INIT:FAR[^\n]*\n)", rb"\1        EXTRN FEP_SET_STATUS:FAR,FEP_BOOT_STATUS:FAR,FEP_SET_DICT:FAR\n")
    edit(work/"SYSINIT.ASM", rb"^([ \t]*CALL[ \t]+DOCONF[^\n]*\n)", rb"\1        CALL FEP_BOOT_STATUS\n")
    edit(work/"SYSINIT.ASM", rb"^([ \t]*DB[ \t]+7,\"COUNTRY\",'Q'[^\n]*\n)", b"\\1        DB 9,\"FEPSTATUS\",'J'\n        DB 7,\"FEPDICT\",'K'\n")
    # Hook the unknown-command branch, avoiding changes to existing short
    # branch distances. GETCHR consumes normalized values and delimiters.
    edit(work/"SYSINIT.ASM", rb"^TRYX:\n[ \t]*JMP[ \t]+BADOP[^\n]*\n", b"""TRYX:
        CMP AH,'J'
        JE JP_CFG
        CMP AH,'K'
        JNE JP_CFG_UNKNOWN
        JMP JP_DICT_CFG
JP_CFG_UNKNOWN:
        JMP BADOP
JP_CFG:
        CMP AL,'O'
        JNE JP_CFG_BAD
        CALL GETCHR
        JC JP_CFG_BAD_EOF
        CMP AL,'N'
        JE JP_CFG_ON
        CMP AL,'F'
        JNE JP_CFG_BAD
        CALL GETCHR
        JC JP_CFG_BAD_EOF
        CMP AL,'F'
        JNE JP_CFG_BAD
        XOR DL,DL
        JMP SHORT JP_CFG_END
JP_CFG_ON:
        MOV DL,1
JP_CFG_END:
        CALL GETCHR
        JC JP_CFG_APPLY_EOF
        CMP AL,10
        JE JP_CFG_APPLY_LF
        CMP AL,0
        JNE JP_CFG_BAD
        ; ORGANIZE emits NUL for the first trailing space/CR.
        ; Accept only additional whitespace through the line end.
JP_CFG_TAIL:
        CALL GETCHR
        JC JP_CFG_APPLY_EOF
        CMP AL,10
        JE JP_CFG_APPLY_LF
        CMP AL,13
        JE JP_CFG_TAIL
        CMP AL,9
        JE JP_CFG_TAIL
        CMP AL,' '
        JE JP_CFG_TAIL
        JMP SHORT JP_CFG_BAD
JP_CFG_APPLY_LF:
        MOV AL,DL
        CALL FEP_SET_STATUS
        CALL GETCHR
        JMP CONFLP
JP_CFG_APPLY_EOF:
        MOV AL,DL
        CALL FEP_SET_STATUS
        JMP ENDFILE
JP_CFG_BAD:
        CMP AL,10
        JNE JP_CFG_BAD_LINE
        MOV DX,OFFSET BADOPM
        CALL PRINT
        CALL GETCHR
        JMP CONFLP
JP_CFG_BAD_LINE:
        JMP BADOP
JP_CFG_BAD_EOF:
        MOV DX,OFFSET BADOPM
        CALL PRINT
        JMP ENDFILE
JP_DICT_CFG:
        ; GETCHR leaves ES:SI on the current byte. Preserve start
        ; across GETCHR calls; count only the normalized first token.
        MOV BX,SI
        XOR DX,DX
JP_DICT_LOOP:
        CMP AL,10
        JE JP_DICT_LF
        OR AL,AL
        JZ JP_DICT_TAIL
        INC DX
        CALL GETCHR
        JNC JP_DICT_LOOP
        JMP SHORT JP_DICT_EOF
JP_DICT_TAIL:
        CALL GETCHR
        JC JP_DICT_EOF
        CMP AL,10
        JE JP_DICT_LF
        CMP AL,13
        JE JP_DICT_TAIL
        CMP AL,9
        JE JP_DICT_TAIL
        CMP AL,' '
        JE JP_DICT_TAIL
        JMP BADOP
JP_DICT_LF:
        MOV SI,BX
        MOV CX,DX
        CALL FEP_SET_DICT
        JNC JP_DICT_NEXT
        JMP JP_CFG_BAD
JP_DICT_NEXT:
        CALL GETCHR
        JMP CONFLP
JP_DICT_EOF:
        MOV SI,BX
        MOV CX,DX
        CALL FEP_SET_DICT
        JNC JP_DICT_END
        JMP JP_CFG_BAD_EOF
JP_DICT_END:
        JMP ENDFILE
""")

    # The inserted command handler increases both forward and backward
    # branch distances across TRYX; 8086 has only short Jcc.
    edit(work/"SYSINIT.ASM", rb"^[ \t]*JZ[ \t]+GETSHPARMS[^\n]*$", b"        JNZ JP_SHELL_MORE\n        JMP NEAR PTR GETSHPARMS\nJP_SHELL_MORE:")
    # ENDSH is also the target of a nearby branch in STORESHELL.
    # Only the backward branch in PARMLOOP crosses the new handler.
    edit(work/"SYSINIT.ASM", rb"^(PARMLOOP:[ \t]*\n[ \t]*CALL[ \t]+GETCHR[^\n]*\n[ \t]*CMP[ \t]+AL,\" \"[^\n]*\n)[ \t]*JB[ \t]+ENDSH[^\n]*$", rb"\1        JAE JP_SHELL_PARAM_MORE\n        JMP NEAR PTR ENDSH\nJP_SHELL_PARAM_MORE:")
