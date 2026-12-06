; FEP foreground display, common subsystem commands only.
; 08h/09h operate on an inclusive column,row rectangle without moving
; the cursor. Never overwrite occupied cells, or cross the screen edge.
FEP_VISIBLE DB 0
FEP_RECT DB 4 DUP(0)
FEP_ATTR DB 0
FEP_BYTES DB 0
FEP_CELLS DB 8 DUP(0)
FEP_SAVED DB 8 DUP(0)

; CONFIG.SYS selects a fixed geometry before COMMAND starts.
FEP_STATUS DB 1
FEP_STATUS_ACTIVE DB 0
FEP_STATUS_DIRTY DB 0
FEP_STATUS_ESC DB 0
FEP_STATUS_ATTR DB 7
FEP_STATUS_GFX DB 7
FEP_REGION DB 7,80,25,0,24,1,0
FEP_CLEAR DB 3,0,7
FEP_BLUE DB 1,0,0,0,1,80H,2,7FH,1,8FH,2
FEP_ATTRSEQ DB 1BH,'G',7

; Counted 09h payloads. JIS characters occupy two cell records.
; [英数] / [ひらがな] / [カタカナ], followed by ASCII help.
FEP_LABEL0 DB 0,24,5,24,7,12
           DB 7,'[',47H,31H,7,51H,47H,3FH,7,74H,7,']'
FEP_LABEL1 DB 0,24,9,24,7,20
           DB 7,'[',47H,24H,7,52H,47H,24H,7,69H
           DB 47H,24H,7,2CH,47H,24H,7,4AH,7,']'
FEP_LABEL2 DB 0,24,9,24,7,20
           DB 7,'[',47H,25H,7,2BH,47H,25H,7,3FH
           DB 47H,25H,7,2BH,47H,25H,7,4AH,7,']'
FEP_HELP DB 12,24,24,24,7,13,'Ctrl+\ : mode'
FEP_LABELS DW OFFSET FEP_LABEL0,OFFSET FEP_LABEL1,OFFSET FEP_LABEL2

PUBLIC FEP_SET_STATUS,FEP_BOOT_STATUS
FEP_SET_STATUS PROC FAR
        MOV CS:[FEP_STATUS],AL
        RET
FEP_SET_STATUS ENDP
FEP_BOOT_STATUS PROC FAR
        PUSHF
        PUSH AX
        PUSH BX
        PUSH CX
        PUSH DX
        PUSH SI
        PUSH DS
        PUSH CS
        POP DS
        CMP BYTE PTR [JP_ACTIVE],0
        JE FEP_BOOT_DONE
        CMP BYTE PTR [FEP_STATUS],0
        JE FEP_BOOT_DONE
        MOV SI,OFFSET FEP_REGION
        MOV CX,7
        MOV AX,0001H
        CALL DWORD PTR CS:[JP_CALL]
        JC FEP_BOOT_DONE
        ; Verify ROM actually reserved the last row.
        MOV AX,000AH
        CALL DWORD PTR CS:[JP_CALL]
        JC FEP_BOOT_DONE
        MOV DX,0FC8AH
        IN AL,DX
        CMP AL,24
        JNE FEP_BOOT_DONE
        MOV BYTE PTR [FEP_STATUS_ACTIVE],1
        CALL FEP_STATUS_DRAW
FEP_BOOT_DONE:
        POP DS
        POP SI
        POP DX
        POP CX
        POP BX
        POP AX
        POPF
        RET
FEP_BOOT_STATUS ENDP

; Observe normal output, not FEP-generated drawing. Native clear commands
; may clear the physical screen despite the reserved scroll region.
FEP_STATUS_NOTE PROC NEAR
        CMP BYTE PTR [FEP_STATUS_ACTIVE],0
        JE FEP_NOTE_DONE
        CMP BYTE PTR [JP_LEAD],0
        JNE FEP_NOTE_DONE
        CMP BYTE PTR [FEP_STATUS_ESC],0
        JE FEP_NOTE_NORMAL
        MOV BYTE PTR [FEP_STATUS_ESC],0
        CMP AL,'*'
        JE FEP_NOTE_DIRTY
        CMP AL,'Y'
        JE FEP_NOTE_DIRTY
        RET
FEP_NOTE_NORMAL:
        CMP AL,1BH
        JNE FEP_NOTE_CLEAR
        MOV BYTE PTR [FEP_STATUS_ESC],1
        RET
FEP_NOTE_CLEAR:
        CMP AL,0CH
        JE FEP_NOTE_DIRTY
        CMP AL,16H
        JE FEP_NOTE_DIRTY
        CMP AL,1AH
        JNE FEP_NOTE_DONE
FEP_NOTE_DIRTY:
        MOV BYTE PTR [FEP_STATUS_DIRTY],1
FEP_NOTE_DONE:
        RET
FEP_STATUS_NOTE ENDP

; Repaint only at boot, mode change or explicit clear, not on each byte.
; 0Dh clears the reserved outside region; 09h draws JIS white glyphs;
; 15h fills only the blue plane, leaving white glyph red/green intact.
; Restore current graphics selection and console attribute.
FEP_STATUS_DRAW PROC NEAR
        PUSH AX
        PUSH BX
        PUSH CX
        PUSH DX
        PUSH SI
        CMP BYTE PTR [FEP_STATUS_ACTIVE],0
        JNE FEP_DRAW_QUERY
        JMP FEP_DRAW_DONE
FEP_DRAW_QUERY:
        MOV AX,000AH
        CALL DWORD PTR CS:[JP_CALL]
        JNC FEP_DRAW_ATTR
        JMP FEP_DRAW_DONE
FEP_DRAW_ATTR:
        MOV DX,0FC85H
        IN AL,DX
        MOV [FEP_ATTRSEQ+2],AL
        MOV AX,0024H
        CALL DWORD PTR CS:[JP_CALL]
        JNC FEP_DRAW_GFX
        JMP FEP_DRAW_DONE
FEP_DRAW_GFX:
        MOV [FEP_STATUS_GFX],AL
        ; Preserve page selection but enable all color planes for clear.
        AND AL,18H
        OR AL,7
        MOV AH,AL
        MOV AL,21H
        CALL DWORD PTR CS:[JP_CALL]
        JC FEP_DRAW_RESTORE
        MOV SI,OFFSET FEP_CLEAR
        MOV CX,3
        MOV AX,000DH
        CALL DWORD PTR CS:[JP_CALL]
        JC FEP_DRAW_RESTORE
        XOR BX,BX
        MOV BL,[FEP_MODE]
        SHL BX,1
        MOV SI,[FEP_LABELS+BX]
        XOR CX,CX
        MOV CL,[SI+5]
        ADD CX,6
        MOV AX,0009H
        CALL DWORD PTR CS:[JP_CALL]
        JC FEP_DRAW_RESTORE
        MOV SI,OFFSET FEP_HELP
        MOV CX,19
        MOV AX,0007H
        CALL DWORD PTR CS:[JP_CALL]
        JC FEP_DRAW_RESTORE
        MOV AL,[FEP_STATUS_GFX]
        AND AL,18H
        OR AL,1
        MOV AH,AL
        MOV AL,21H
        CALL DWORD PTR CS:[JP_CALL]
        JC FEP_DRAW_RESTORE
        MOV SI,OFFSET FEP_BLUE
        MOV CX,11
        MOV AX,0015H
        CALL DWORD PTR CS:[JP_CALL]
        JC FEP_DRAW_RESTORE
        MOV BYTE PTR [FEP_STATUS_DIRTY],0
FEP_DRAW_RESTORE:
        MOV AH,[FEP_STATUS_GFX]
        MOV AL,21H
        CALL DWORD PTR CS:[JP_CALL]
        MOV SI,OFFSET FEP_ATTRSEQ
        MOV AX,0303H
        CALL DWORD PTR CS:[JP_CALL]
FEP_DRAW_DONE:
        POP SI
        POP DX
        POP CX
        POP BX
        POP AX
        RET
FEP_STATUS_DRAW ENDP

; Hide before processing any raw key or normal console output.
FEP_HIDE PROC NEAR
        PUSH AX
        PUSH BX
        PUSH CX
        PUSH SI
        PUSH DI
        CMP BYTE PTR [FEP_VISIBLE],0
        JE FEP_HIDE_DONE
        XOR CX,CX
        MOV CL,[FEP_BYTES]
        XOR BX,BX
FEP_RESTORE:
        MOV AL,[FEP_SAVED+BX]
        MOV [FEP_CELLS+BX],AL
        INC BX
        LOOP FEP_RESTORE
        CALL FEP_PAINT
        MOV BYTE PTR [FEP_VISIBLE],0
FEP_HIDE_DONE:
        POP DI
        POP SI
        POP CX
        POP BX
        POP AX
        RET
FEP_HIDE ENDP

; Show only pending ASCII letters at the current cursor. Never advance
; DOS/ROM cursor, never expose preview through DOS input or redirection.
FEP_SHOW PROC NEAR
        PUSH AX
        PUSH BX
        PUSH CX
        PUSH DX
        PUSH SI
        PUSH DI
        CMP BYTE PTR [FEP_VISIBLE],0
        JE FEP_SHOW_NEW
        JMP FEP_SHOW_DONE
FEP_SHOW_NEW:
        CMP BYTE PTR [FEP_LEN],0
        JNE FEP_SHOW_QUERY
        JMP FEP_SHOW_DONE
FEP_SHOW_QUERY:
        CMP BYTE PTR [JP_LEAD],0
        JE FEP_SHOW_SAFE
        JMP FEP_SHOW_DONE
FEP_SHOW_SAFE:
        MOV AX,000AH
        CALL DWORD PTR CS:[JP_CALL]
        JNC FEP_SHOW_POS
        JMP FEP_SHOW_DONE
FEP_SHOW_POS:
        CMP BYTE PTR [FEP_STATUS_ACTIVE],0
        JE FEP_SHOW_PHYSICAL
        CMP AL,24
        JB FEP_SHOW_ROW
        JMP FEP_SHOW_DONE
FEP_SHOW_PHYSICAL:
        CMP AL,25
        JB FEP_SHOW_ROW
        JMP FEP_SHOW_DONE
FEP_SHOW_ROW:
        MOV [FEP_RECT],AH
        MOV [FEP_RECT+1],AL
        MOV [FEP_RECT+3],AL
        MOV AL,[FEP_LEN]
        DEC AL
        ADD AL,AH
        CMP AL,80
        JB FEP_SHOW_COL
        JMP FEP_SHOW_DONE
FEP_SHOW_COL:
        MOV [FEP_RECT+2],AL
        MOV AL,[FEP_LEN]
        SHL AL,1
        MOV [FEP_BYTES],AL
        MOV SI,OFFSET FEP_RECT
        MOV CX,4
        MOV AX,0008H
        CALL DWORD PTR CS:[JP_CALL]
        JNC FEP_SHOW_COUNT
        JMP FEP_SHOW_DONE
FEP_SHOW_COUNT:
        CMP AH,[FEP_BYTES]
        JNE FEP_SHOW_DONE
        ; Read each attribute/character; reject any nonblank or JIS cell.
        MOV DX,0FC84H
        XOR BX,BX
        XOR SI,SI
        XOR CX,CX
        MOV CL,[FEP_LEN]
FEP_SHOW_SCAN:
        IN AL,DX
        TEST AL,0C0H
        JNZ FEP_SHOW_DONE
        MOV [FEP_SAVED+BX],AL
        MOV [FEP_CELLS+BX],AL
        INC DX
        INC BX
        IN AL,DX
        CMP AL,20H
        JNE FEP_SHOW_DONE
        MOV [FEP_SAVED+BX],AL
        MOV AL,[FEP_ROM+SI]
        MOV [FEP_CELLS+BX],AL
        INC DX
        INC BX
        INC SI
        LOOP FEP_SHOW_SCAN
        CALL FEP_PAINT
        JC FEP_SHOW_DONE
        MOV BYTE PTR [FEP_VISIBLE],1
FEP_SHOW_DONE:
        POP DI
        POP SI
        POP DX
        POP CX
        POP BX
        POP AX
        RET
FEP_SHOW ENDP

FEP_PAINT PROC NEAR
        MOV SI,OFFSET FEP_RECT
        XOR CX,CX
        MOV CL,[FEP_BYTES]
        ADD CX,6
        MOV AX,0009H
        CALL DWORD PTR CS:[JP_CALL]
        RET
FEP_PAINT ENDP
