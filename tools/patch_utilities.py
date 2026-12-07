"""Japanese utility patches applied to copies of pinned DOS 2.11 sources."""
from build_core import edit


def patch_edlin(work):
    for name in ("EDLIN", "EDLPROC"):
        edit(work/(name+".ASM"), rb"^(KANJI[ \t]+EQU[ \t]+)FALSE\b", rb"\1TRUE")
    p=work/"EDLPROC.ASM"
    edit(p, rb"^([ \t]*CMP[ \t]+AL,)0FCH\b", rb"\g<1>0EFH")
    # The historical conditional search loses BX and has inconsistent
    # byte order. Search only at complete character boundaries instead.
    # Preserve the caller's LSTFND = match start + 1 convention.
    edit(p, rb"^[ \t]*MOV[ \t]+AL,\[TXT1\+1\][^\n]*\n[ \t]*MOV[ \t]+CX,\[SRCHCNT\][^\n]*\n[ \t]*MOV[ \t]+DI,\[LSTFND\][^\n]*\nSCAN:[\s\S]*?^[ \t]*MOV[ \t]+\[SRCHCNT\],CX", b"""
        MOV     CX,[SRCHCNT]
        MOV     DI,[LSTFND]
        ; Continuing after a prior match may start at its trail.
        ; Walk from NUMPOS to align the initial position.
        MOV     SI,[NUMPOS]
JP_ALIGN:
        CMP     SI,DI
        JAE     JP_ALIGNED
        MOV     AL,[SI]
        INC     SI
        CALL    TESTKANJ
        JZ      JP_ALIGN
        CMP     SI,[ENDTXT]
        JAE     JP_ALIGN
        CMP     BYTE PTR [SI],40H
        JB      JP_ALIGN
        CMP     BYTE PTR [SI],0FCH
        JA      JP_ALIGN
        CMP     BYTE PTR [SI],7FH
        JE      JP_ALIGN
        INC     SI
        JMP     JP_ALIGN
JP_ALIGNED:
        MOV     AX,SI
        SUB     AX,DI
        CMP     AX,CX
        JA      JP_NOTFOUND
        SUB     CX,AX
        MOV     DI,SI
JP_SCAN:
        CMP     CX,[OLDLEN]
        JB      JP_NOTFOUND
        CMP     WORD PTR [OLDLEN],0
        JE      JP_NOTFOUND
        PUSH    CX
        PUSH    DI
        MOV     SI,1+OFFSET DG:TXT1
        MOV     CX,[OLDLEN]
        REPE    CMPSB
        POP     DI
        POP     CX
        JE      JP_MATCH
JP_SCAN_ADVANCE:
        MOV     AL,[DI]
        INC     DI
        DEC     CX
        CALL    TESTKANJ
        JZ      JP_SCAN
        JCXZ    JP_NOTFOUND
        CMP     BYTE PTR [DI],40H
        JB      JP_SCAN
        CMP     BYTE PTR [DI],0FCH
        JA      JP_SCAN
        CMP     BYTE PTR [DI],7FH
        JE      JP_SCAN
        INC     DI
        DEC     CX
        JMP     JP_SCAN
JP_NOTFOUND:
        OR      AL,1
        RET
JP_MATCH:
        ; Reject a match ending inside a DBCS character.
        PUSH    CX
        PUSH    DI
        MOV     CX,[OLDLEN]
JP_MATCH_CHECK:
        MOV     AL,[DI]
        INC     DI
        DEC     CX
        CALL    TESTKANJ
        JZ      JP_MATCH_NEXT
        JCXZ    JP_MATCH_PARTIAL
        CMP     BYTE PTR [DI],40H
        JB      JP_MATCH_NEXT
        CMP     BYTE PTR [DI],0FCH
        JA      JP_MATCH_NEXT
        CMP     BYTE PTR [DI],7FH
        JE      JP_MATCH_NEXT
        INC     DI
        DEC     CX
JP_MATCH_NEXT:
        JCXZ    JP_MATCH_COMPLETE
        JMP     JP_MATCH_CHECK
JP_MATCH_PARTIAL:
        POP     DI
        POP     CX
        JMP     JP_SCAN_ADVANCE
JP_MATCH_COMPLETE:
        POP     DI
        POP     CX
        INC     DI
        DEC     CX
        MOV     [SRCHCNT],CX""")
    # Replace historical directory search with straightforward forward
    # scan. BX points to final filename byte (NUL excluded).
    p=work/"EDLIN.ASM"
    edit(p, rb"^[ \t]*IF[ \t]+KANJI\n[ \t]*mov[ \t]+dx,offset dg: fname_buffer[\s\S]*?^same_dirj:\n[ \t]*ELSE", b"""
        IF KANJI
        MOV     BX,DI
        INC     BX
        MOV     DI,OFFSET DG:fname_buffer
        XOR     DX,DX
JP_DIR_SCAN:
        CMP     DI,BX
        JAE     JP_DIR_END
        MOV     AL,[DI]
        INC     DI
        CALL    TESTKANJ
        JZ      JP_DIR_SINGLE
        CMP     DI,BX
        JAE     JP_DIR_END
        INC     DI
        JMP     JP_DIR_SCAN
JP_DIR_SINGLE:
        CMP     AL,DG:[dirchar]
        JNE     JP_DIR_SCAN
        MOV     DX,DI
        JMP     JP_DIR_SCAN
JP_DIR_END:
        OR      DX,DX
        JZ      JP_DIR_NONE
        MOV     DI,DX
        DEC     DI
        DEC     DI
        MOV     CX,DI
        SUB     CX,OFFSET DG:fname_buffer
        INC     CX
        JMP     SHORT sj1
JP_DIR_NONE:
        ELSE""")


def patch_find(work):
    p=work/"FIND.ASM"
    edit(p, rb"^(KANJI[ \t]+equ[ \t]+)FALSE\b", rb"\1TRUE")
    edit(p, rb"^([ \t]*cmp[ \t]+al,)0fdh\b", rb"\g<1>0f0h")
    # Replace the original conditional matcher: failed partial matches
    # must restart from the next character after the original start.
    # DX is pattern length minus one, BX is the complete line length.
    edit(p, rb"^IF[ \t]+KANJI\n\n[ \t]*push[ \t]+dx[\s\S]*?^a_matchk:\n[ \t]*pop[ \t]+dx", b"""IF KANJI
JP_FIND_SCAN:
        CMP     CX,DX
        JA      JP_FIND_COMPARE
        JMP     try_again_opt
JP_FIND_COMPARE:
        PUSH    CX
        PUSH    DI
        MOV     CX,DX
        INC     CX
        MOV     SI,OFFSET st_buffer
        REPE    CMPSB
        POP     DI
        POP     CX
        JNE     JP_FIND_ADVANCE
        ; Match must end on a complete character boundary.
        PUSH    CX
        PUSH    DI
        MOV     CX,DX
        INC     CX
JP_FIND_END:
        CALL    next_kchar
        JC      JP_FIND_SPLIT
        JCXZ    JP_FIND_MATCH
        JMP     JP_FIND_END
JP_FIND_SPLIT:
        POP     DI
        POP     CX
        JMP     SHORT JP_FIND_ADVANCE
JP_FIND_MATCH:
        POP     DI
        POP     CX
        JMP     SHORT a_matchk
JP_FIND_ADVANCE:
        CALL    next_kchar
        JNC     JP_FIND_SCAN
        JMP     try_again_opt
a_matchk:""")
    # Validate the trail before skipping it; a truncated lead must not
    # consume the following line's CR/LF or read beyond the given count.
    edit(p, rb"^[ \t]*call[ \t]+is_prefix[^\n]*\n[ \t]*jnc[ \t]+no_p[^\n]*\n[ \t]*inc[ \t]+di[^\n]*\n[ \t]*dec[ \t]+cx[^\n]*\n[ \t]*jcxz[ \t]+no_kleft[^\n]*", b"""
        call    is_prefix
        jnc     no_p
        cmp     cx,2
        jb      no_kleft
        cmp     byte ptr [di+1],40h
        jb      no_p
        cmp     byte ptr [di+1],0fch
        ja      no_p
        cmp     byte ptr [di+1],7fh
        je      no_p
        inc     di
        dec     cx""")


def patch_more(work):
    p=work/"MORE.ASM"
    edit(p, rb"^(IBMVER[ \t]+EQU[ \t]+)TRUE\b", rb"\1FALSE")
    edit(p, rb"^(MSVER[ \t]+EQU[ \t]+)FALSE\b", rb"\1TRUE")
    edit(p, rb"^(KANJI[ \t]+EQU[ \t]+)FALSE\b", rb"\1TRUE")
    # Count fullwidth characters as two cells, never display prompt
    # between lead and trail, even across READ buffer boundaries.
    edit(p, rb"^TLOOP:\n[ \t]*LODSB", b"""TLOOP:
        LODSB
        CMP     BYTE PTR JP_LEAD,0
        JE      JP_MORE_NEW
        MOV     BYTE PTR JP_LEAD,0
        CMP     AL,40H
        JB      JP_MORE_BAD
        CMP     AL,0FCH
        JA      JP_MORE_BAD
        CMP     AL,7FH
        JE      JP_MORE_BAD
        MOV     AH,AL
        MOV     DL,JP_PENDING
        PUSH    AX
        MOV     AH,STD_CON_OUTPUT
        INT     21H
        POP     AX
        MOV     AL,AH
        INC     BYTE PTR CURCOL
        JMP     SHORT JP_MORE_COUNT
JP_MORE_BAD:
        PUSH    AX
        MOV     DL,'?'
        MOV     AH,STD_CON_OUTPUT
        INT     21H
        POP     AX
JP_MORE_NEW:
        CMP     AL,81H
        JB      JP_MORE_NORMAL
        CMP     AL,9FH
        JBE     JP_MORE_LEAD
        CMP     AL,0E0H
        JB      JP_MORE_NORMAL
        CMP     AL,0EFH
        JA      JP_MORE_NORMAL
JP_MORE_LEAD:
        MOV     JP_PENDING,AL
        MOV     BYTE PTR JP_LEAD,1
        MOV     AH,CURCOL
        CMP     AH,MAXCOL
        JB      JP_MORE_WAIT
        INC     BYTE PTR CURROW
        MOV     BYTE PTR CURCOL,1
JP_MORE_WAIT:
        JMP     CHARLOOP
JP_MORE_NORMAL:""")
    edit(p, rb"^[ \t]*INC[ \t]+BYTE PTR CURCOL\n[ \t]*MOV[ \t]+AH,CURCOL", b"JP_MORE_COUNT:\n        INC     BYTE PTR CURCOL\n        MOV     AH,CURCOL")
    # The new lead/trail branches cross the original control parser.
    edit(p, rb"^[ \t]*JMP[ \t]+SHORT JP_MORE_COUNT", b"        JMP NEAR PTR JP_MORE_COUNT")
    edit(p, rb"^MAXROW[ \t]+DB[ \t]+24", b"JP_LEAD DB 0\nJP_PENDING DB 0\nMAXROW  DB 24")


def patch_sort(work):
    # Japanese ordering is bytewise Shift-JIS order, not English
    # collation-table order (which modifies trail bytes).
    src=work/"SORT.ASM"
    edit(src, rb"^(internat[ \t]+equ[ \t]+)true\b", rb"\1false")
    edit(work/"SORTMES.ASM", rb"^(internat[ \t]+equ[ \t]+)true\b", rb"\1false")
    # 1000h paragraphs wraps to zero bytes when multiplied by 16.
    # Leave space for the final record terminator and reject allocations
    # too small for the temporary record and input buffer.
    edit(src, rb"^([ \t]*MOV[ \t]+BX,)1000H[^\n]*$", rb"\g<1>0FFFH")
    edit(src, rb"^[ \t]*OR[ \t]+BX,BX[^\n]*\n[ \t]*JNZ[ \t]+GET_MEM[^\n]*", b"        CMP BX,17H\n        JAE GET_MEM")
    edit(src, rb"^([ \t]*SUB[ \t]+CX,MAXREC \+ 2)[^\n]*$", b"        SUB CX,MAXREC + 6")
    # Read errors must not be interpreted as successful byte counts.
    edit(src, rb"^([ \t]*sys[ \t]+READ[^\n]*\n)([ \t]*ADD[ \t]+DX,AX)", rb"\1        JC SIZERR\n\2")


def patch_chkdsk(work):
    p=work/"CHKPROC.ASM"
    # When repairing a broken parent link, scan forward and remember
    # true separators, never a Shift-JIS 5Ch trail. DS is DOS's DPB.
    edit(p, rb"^FINDEND:[\s\S]*?^SETTERM:", b"""        XOR     BX,BX
JP_PARENT_SCAN:
        LODSB
        OR      AL,AL
        JZ      JP_PARENT_DONE
        CMP     AL,81H
        JB      JP_PARENT_SINGLE
        CMP     AL,9FH
        JBE     JP_PARENT_LEAD
        CMP     AL,0E0H
        JB      JP_PARENT_SINGLE
        CMP     AL,0EFH
        JA      JP_PARENT_SINGLE
JP_PARENT_LEAD:
        CMP     BYTE PTR [SI],0
        JE      JP_PARENT_DONE
        INC     SI
        JMP     JP_PARENT_SCAN
JP_PARENT_SINGLE:
        CMP     AL,'/'
        JE      JP_PARENT_SEP
        CMP     AL,5CH
        JNE     JP_PARENT_SCAN
JP_PARENT_SEP:
        MOV     BX,SI
        DEC     BX
        JMP     JP_PARENT_SCAN
JP_PARENT_DONE:
        OR      BX,BX
        JZ      SETROOT
        MOV     SI,BX
SETTERM:""")
    # Convert FAT's special first-byte encoding before passing a name
    # to the pathname API. Other bytes are copied unchanged.
    edit(work/"CHKDSK.ASM", rb"^(FCB_TO_ASCZ:[^\n]*\n[ \t]*MOV[ \t]+CX,8[^\n]*\nMAINNAME:\n[ \t]*LODSB)", rb"\1\n        CMP     CX,8\n        JNE     JP_FCB_BYTE\n        CMP     AL,05H\n        JNE     JP_FCB_BYTE\n        MOV     AL,0E5H\nJP_FCB_BYTE:")


def patch_fc(work):
    edit(work/"FC.ASM", rb"^ic_compare:[\s\S]*?^isa_white:", b"""ic_compare:
ib_compare:
        POP     DI
        POP     SI
        PUSH    SI
        PUSH    DI
        MOV     BYTE PTR [ib_first1],TRUE
        MOV     BYTE PTR [ib_first2],TRUE
JP_FC_COMPARE:
        LEA     BX,[ib_first1]
        CALL    JP_FC_TOKEN
        PUSHF
        PUSH    AX
        XCHG    SI,DI
        LEA     BX,[ib_first2]
        CALL    JP_FC_TOKEN
        XCHG    SI,DI
        POP     DX
        JC      JP_FC_SECOND_END
        POPF
        JC      JP_FC_DIFFER
        CMP     AX,DX
        JE      JP_FC_COMPARE
JP_FC_DIFFER:
        JMP     sd3
JP_FC_SECOND_END:
        POPF
        JNC     JP_FC_DIFFER
        JMP     sd4

; DS:SI input, BX points to first-token flag. CF=end of line.
JP_FC_TOKEN:
        LODSB
        CMP     AL,CR
        JE      JP_FC_END
        CMP     [flg_w],TRUE
        JNE     JP_FC_NONSPACE
        CALL    isa_white
        JNC     JP_FC_NONSPACE
JP_FC_WHITES:
        MOV     AL,[SI]
        CALL    isa_white
        JNC     JP_FC_WHITE_END
        INC     SI
        JMP     SHORT JP_FC_WHITES
JP_FC_WHITE_END:
        CMP     AL,CR
        JE      JP_FC_TOKEN
        CMP     BYTE PTR [BX],TRUE
        JE      JP_FC_TOKEN
        MOV     AX,20H
        CLC
        RET
JP_FC_NONSPACE:
        MOV     BYTE PTR [BX],FALSE
        XOR     AH,AH
        CMP     AL,81H
        JB      JP_FC_SINGLE
        CMP     AL,9FH
        JBE     JP_FC_LEAD
        CMP     AL,0E0H
        JB      JP_FC_SINGLE
        CMP     AL,0EFH
        JA      JP_FC_SINGLE
JP_FC_LEAD:
        MOV     AH,[SI]
        CMP     AH,40H
        JB      JP_FC_BAD
        CMP     AH,0FCH
        JA      JP_FC_BAD
        CMP     AH,7FH
        JE      JP_FC_BAD
        INC     SI
        CLC
        RET
JP_FC_BAD:
        XOR     AH,AH
JP_FC_SINGLE:
        CMP     [flg_c],TRUE
        JNE     JP_FC_DONE
        CALL    make_caps
JP_FC_DONE:
        CLC
        RET
JP_FC_END:
        STC
        RET

isa_white:""")
    # Longer comparator makes the original conditional jumps distant.
    edit(work/"FC.ASM", rb"^[ \t]*je[ \t]+ib_compare[^\n]*$", b"        JNE JP_FC_NO_W\n        JMP ib_compare\nJP_FC_NO_W:")
    edit(work/"FC.ASM", rb"^[ \t]*je[ \t]+ic_compare[^\n]*$", b"        JNE JP_FC_NO_C\n        JMP ic_compare\nJP_FC_NO_C:")


def patch_debug(work):
    # Use DOS I/O, not PC BIOS video/parity handling.
    edit(work/"DEBEQU.ASM", rb"^(IBMVER[ \t]+EQU[ \t]+)true\b", rb"\1false")
    edit(work/"DEBEQU.ASM", rb"^(MSVER[ \t]+EQU[ \t]+)false\b", rb"\1true")
    p=work/"DEBCOM2.ASM"
    # GETCHRUP returns the lead and consumes the valid trail without
    # modifying it. The pathname parser sees only character starts.
    edit(p, rb"^GETCHRUP:\n[ \t]*LODSB", b"""GETCHRUP:
        LODSB
        CMP     AL,81H
        JB      JP_DEBUG_ASCII
        CMP     AL,9FH
        JBE     JP_DEBUG_LEAD
        CMP     AL,0E0H
        JB      JP_DEBUG_ASCII
        CMP     AL,0EFH
        JA      JP_DEBUG_ASCII
JP_DEBUG_LEAD:
        CMP     BYTE PTR [SI],40H
        JB      GCUR
        CMP     BYTE PTR [SI],0FCH
        JA      GCUR
        CMP     BYTE PTR [SI],7FH
        JE      GCUR
        INC     SI
        RET
JP_DEBUG_ASCII:""")
    # SKIP_FILE must also skip whole pairs, without uppercasing.
    edit(p, rb"^FIND_DELIM:\n[ \t]*LODSB", b"""FIND_DELIM:
        LODSB
        CMP     AL,81H
        JB      JP_DEBUG_DELIM
        CMP     AL,9FH
        JBE     JP_DEBUG_SKIP
        CMP     AL,0E0H
        JB      JP_DEBUG_DELIM
        CMP     AL,0EFH
        JA      JP_DEBUG_DELIM
JP_DEBUG_SKIP:
        CMP     BYTE PTR [SI],40H
        JB      JP_DEBUG_DELIM
        CMP     BYTE PTR [SI],0FCH
        JA      JP_DEBUG_DELIM
        CMP     BYTE PTR [SI],7FH
        JE      JP_DEBUG_DELIM
        INC     SI
        JMP     SHORT FIND_DELIM
JP_DEBUG_DELIM:""")
    # DX must point at the first byte, not the last byte of the first
    # DBCS character. GETCHRUP can advance SI by two.
    edit(p, rb"^OPEN1:[ \t]*CALL[ \t]+GETCHRUP", b"OPEN1:  MOV DX,SI\n        CALL GETCHRUP")
    edit(p, rb"^[ \t]*MOV[ \t]+DX,SI[^\n]*; SAVE POINTER TO BEGINNING\n[ \t]*DEC[ \t]+DX[^\n]*\n", b"")
    # Clear stale extension pointer on true path separators (including
    # directory names containing dots). A 5Ch trail never reaches here.
    edit(p, rb'^OPEN2:[ \t]*CMP[ \t]+AL,"\."', b"""OPEN2:  CMP AL,5CH
        JE JP_DEBUG_RESET_EXT
        CMP AL,'/'
        JNE JP_DEBUG_DOT
JP_DEBUG_RESET_EXT:
        MOV WORD PTR [EXTPTR],0
JP_DEBUG_DOT:
        CMP AL,2EH"""))


PATCHES = {
    "EDLIN": patch_edlin,
    "FIND": patch_find,
    "MORE": patch_more,
    "SORT": patch_sort,
    "FC": patch_fc,
    "DEBUG": patch_debug,
}
