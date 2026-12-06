; FEP foreground display, common subsystem commands only.
; 08h/09h operate on an inclusive column,row rectangle without moving
; the cursor. Never overwrite occupied cells, or cross the screen edge.
FEP_VISIBLE DB 0
FEP_RECT DB 4 DUP(0)
FEP_ATTR DB 0
FEP_BYTES DB 0
FEP_CELLS DB 8 DUP(0)
FEP_SAVED DB 8 DUP(0)

; Cursor shapes: ASCII full/default, hiragana underline, katakana half.
; Native ESC . R10 R11, sent as one counted 03h command.
FEP_SHAPES DB 1BH,2EH,40H,0FH
           DB 1BH,2EH,4DH,0FH
           DB 1BH,2EH,47H,0FH
FEP_CURSOR PROC NEAR
        PUSH AX
        PUSH BX
        PUSH CX
        PUSH SI
        XOR BX,BX
        MOV BL,[FEP_MODE]
        SHL BX,1
        SHL BX,1
        MOV SI,OFFSET FEP_SHAPES
        ADD SI,BX
        MOV AX,0403H
        CALL DWORD PTR CS:[JP_CALL]
        POP SI
        POP CX
        POP BX
        POP AX
        RET
FEP_CURSOR ENDP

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
