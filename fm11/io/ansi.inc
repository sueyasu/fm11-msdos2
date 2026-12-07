; JP-6B common CON-only ANSI subset. No DOS reentry.
; State persists across writes. Native non-CSI escapes are passed through
; with their arguments intact. DBCS trail processing precedes ANSI.
JP_CALL DD 07600045H
ANSI_STATE DB 0             ; 0 normal, 1 ESC, 2 CSI, 3 discard CSI
ANSI_NATIVE DB 0
ANSI_N DB 0
ANSI_P DB 8 DUP(0)
ANSI_SAVED DW 0
ANSI_VALID DB 0
ANSI_COLS DB 80
ANSI_ROWS DB 25
ANSI_ATTR DB 7
ANSI_POS DW 0
ANSI_RECT DB 7,20H,0,0,0,0,0,0,0,0,0EH
ANSI_COLORS DB 0,2,4,6,1,3,5,7

ANSI_OUT PROC NEAR
        PUSH BX
        PUSH CX
        PUSH DX
        PUSH SI
        PUSH DI
IF JAPANESE
        CMP BYTE PTR [JP_LEAD],0
        JE ANSI_NO_LEAD
        ; An ESC cannot be a valid trail. Recover the dangling lead
        ; and still recognize the following CSI.
        CMP AL,1BH
        JE ANSI_J1
        JMP NEAR PTR ANSI_RAW
ANSI_J1:
        MOV BYTE PTR [JP_LEAD],0
        MOV AL,'?'
        CALL DWORD PTR CS:[HWOUT]
        JNC ANSI_J2
        JMP NEAR PTR ANSI_RETURN
ANSI_J2:
        MOV AL,1BH
ANSI_NO_LEAD:
ENDIF
        CMP BYTE PTR [ANSI_NATIVE],0
        JE ANSI_STATE_TEST
        DEC BYTE PTR [ANSI_NATIVE]
        JMP ANSI_NATIVE_OUT
ANSI_STATE_TEST:
        CMP AL,1BH
        JNE ANSI_NOT_ESC
        MOV BYTE PTR [ANSI_STATE],1
        JMP ANSI_OK
ANSI_NOT_ESC:
        CMP BYTE PTR [ANSI_STATE],0
        JNE ANSI_J3
        JMP NEAR PTR ANSI_RAW
ANSI_J3:
        CMP BYTE PTR [ANSI_STATE],1
        JE ANSI_J4
        JMP NEAR PTR ANSI_CSI
ANSI_J4:
        MOV BYTE PTR [ANSI_STATE],0
        CMP AL,'['
        JNE ANSI_NATIVE_ESC
        MOV BYTE PTR [ANSI_STATE],2
        MOV BYTE PTR [ANSI_N],0
        XOR BX,BX
ANSI_ZERO:
        MOV BYTE PTR [ANSI_P+BX],0
        INC BX
        CMP BX,8
        JB ANSI_ZERO
        JMP ANSI_OK
ANSI_NATIVE_ESC:
        ; Keep the native parser synchronized even across DOS requests.
        CMP AL,'G'
        JNE ANSI_NATIVE_TWO
        MOV BYTE PTR [ANSI_NATIVE],1
        JMP SHORT ANSI_SEND_ESC
ANSI_NATIVE_TWO:
        CMP AL,'='
        JE ANSI_TWO
        CMP AL,'.'
        JNE ANSI_SEND_ESC
ANSI_TWO:
        MOV BYTE PTR [ANSI_NATIVE],2
ANSI_SEND_ESC:
        PUSH AX
        MOV AL,1BH
IF JAPANESE
        CALL FEP_STATUS_NOTE
ENDIF
        CALL DWORD PTR CS:[HWOUT]
        POP AX
        JNC ANSI_J5
        JMP NEAR PTR ANSI_RETURN
ANSI_J5:
ANSI_NATIVE_OUT:
IF JAPANESE
        CALL FEP_STATUS_NOTE
ENDIF
        CALL DWORD PTR CS:[HWOUT]
        JMP ANSI_RETURN
ANSI_RAW:
IF JAPANESE
        CALL FEP_STATUS_NOTE
        CALL JP_OUT
ELSE
        CALL DWORD PTR CS:[HWOUT]
ENDIF
        JMP ANSI_RETURN
ANSI_CSI:
        CMP AL,18H
        JE ANSI_CANCEL
        CMP AL,1AH
        JE ANSI_CANCEL
        CMP AL,40H
        JB ANSI_PARAM
        CMP AL,7EH
        JA ANSI_CANCEL
        CMP BYTE PTR [ANSI_STATE],3
        JE ANSI_CANCEL
        MOV BYTE PTR [ANSI_STATE],0
        CALL ANSI_EXEC
        JMP ANSI_RETURN
ANSI_CANCEL:
        MOV BYTE PTR [ANSI_STATE],0
        JMP ANSI_OK
ANSI_PARAM:
        CMP BYTE PTR [ANSI_STATE],3
        JE ANSI_OK
        XOR BX,BX
        MOV BL,[ANSI_N]
        CMP AL,';'
        JNE ANSI_DIGIT
        CMP BL,7
        JAE ANSI_DISCARD
        INC BYTE PTR [ANSI_N]
        JMP ANSI_OK
ANSI_DIGIT:
        SUB AL,'0'
        CMP AL,9
        JA ANSI_DISCARD
        MOV DL,AL
        MOV AL,[ANSI_P+BX]
        MOV AH,10
        MUL AH
        ADD AL,DL
        ADC AH,0
        OR AH,AH
        JZ ANSI_STORE
        MOV AL,255
ANSI_STORE:
        MOV [ANSI_P+BX],AL
        JMP ANSI_OK
ANSI_DISCARD:
        MOV BYTE PTR [ANSI_STATE],3
ANSI_OK:
        CLC
ANSI_RETURN:
        POP DI
        POP SI
        POP DX
        POP CX
        POP BX
        RET
ANSI_OUT ENDP

; Query cursor, dimensions and current native attribute. AH=col, AL=row.
ANSI_QUERY PROC NEAR
        MOV AX,000AH
        CALL DWORD PTR CS:[JP_CALL]
        JC ANSI_QUERY_DONE
        MOV [ANSI_POS],AX
        MOV DX,0FC85H
        IN AL,DX
        AND AL,3FH
        MOV [ANSI_ATTR],AL
        MOV DX,0FC87H
        IN AL,DX
        CMP AL,40
        JE ANSI_WIDTH
        MOV AL,80
ANSI_WIDTH:
        MOV [ANSI_COLS],AL
        MOV DX,0FC8AH
        IN AL,DX
        CMP AL,20
        JB ANSI_HEIGHT_DEFAULT
        CMP AL,25
        JBE ANSI_HEIGHT
ANSI_HEIGHT_DEFAULT:
        MOV AL,25
ANSI_HEIGHT:
        MOV [ANSI_ROWS],AL
        CLC
ANSI_QUERY_DONE:
        RET
ANSI_QUERY ENDP

; AX=col:row, zero based. Clamp to active console (top=0).
ANSI_CURSOR PROC NEAR
        CMP AL,[ANSI_ROWS]
        JB ANSI_ROW_OK
        MOV AL,[ANSI_ROWS]
        DEC AL
ANSI_ROW_OK:
        CMP AH,[ANSI_COLS]
        JB ANSI_COL_OK
        MOV AH,[ANSI_COLS]
        DEC AH
ANSI_COL_OK:
        MOV BX,AX
        MOV AL,1BH
        CALL DWORD PTR CS:[HWOUT]
        JC ANSI_CURSOR_DONE
        MOV AL,'='
        CALL DWORD PTR CS:[HWOUT]
        JC ANSI_CURSOR_DONE
        MOV AL,BL
        ADD AL,20H
        CALL DWORD PTR CS:[HWOUT]
        JC ANSI_CURSOR_DONE
        MOV AL,BH
        ADD AL,20H
        CALL DWORD PTR CS:[HWOUT]
ANSI_CURSOR_DONE:
        RET
ANSI_CURSOR ENDP

; AL=CSI final. Unsupported finals are consumed.
ANSI_EXEC PROC NEAR
        MOV DL,AL
        PUSH DX
        CALL ANSI_QUERY
        POP DX
        JNC ANSI_EXEC_READY
        RET
ANSI_EXEC_READY:
        MOV AL,DL
        CMP AL,'m'
        JNE ANSI_J6
        JMP NEAR PTR ANSI_SGR_JUMP
ANSI_J6:
        CMP AL,'J'
        JNE ANSI_J7
        JMP NEAR PTR ANSI_ERASE_JUMP
ANSI_J7:
        CMP AL,'K'
        JNE ANSI_J8
        JMP NEAR PTR ANSI_ERASE_JUMP
ANSI_J8:
        CMP AL,'s'
        JNE ANSI_J9
        JMP NEAR PTR ANSI_SAVE
ANSI_J9:
        CMP AL,'u'
        JNE ANSI_J10
        JMP NEAR PTR ANSI_RESTORE
ANSI_J10:
        CMP AL,'H'
        JNE ANSI_J11
        JMP NEAR PTR ANSI_ABSOLUTE
ANSI_J11:
        CMP AL,'f'
        JNE ANSI_J14
        JMP NEAR PTR ANSI_ABSOLUTE
ANSI_J14:
        MOV BX,[ANSI_POS]
        MOV CL,[ANSI_P]
        OR CL,CL
        JNZ ANSI_REL
        INC CL
ANSI_REL:
        CMP AL,'A'
        JE ANSI_UP
        CMP AL,'B'
        JE ANSI_DOWN
        CMP AL,'C'
        JE ANSI_RIGHT
        CMP AL,'D'
        JE ANSI_J12
        JMP NEAR PTR ANSI_EXEC_OK
ANSI_J12:
        SUB BH,CL
        JNC ANSI_MOVE
        XOR BH,BH
        JMP SHORT ANSI_MOVE
ANSI_UP:
        SUB BL,CL
        JNC ANSI_MOVE
        XOR BL,BL
        JMP SHORT ANSI_MOVE
ANSI_DOWN:
        ADD BL,CL
        JNC ANSI_MOVE
        MOV BL,255
        JMP SHORT ANSI_MOVE
ANSI_RIGHT:
        ADD BH,CL
        JNC ANSI_MOVE
        MOV BH,255
ANSI_MOVE:
        MOV AX,BX
        JMP ANSI_CURSOR
ANSI_ABSOLUTE:
        MOV AL,[ANSI_P]
        MOV AH,[ANSI_P+1]
        OR AL,AL
        JZ ANSI_ABS_COL
        DEC AL
ANSI_ABS_COL:
        OR AH,AH
        JZ ANSI_ABS_DONE
        DEC AH
ANSI_ABS_DONE:
        JMP ANSI_CURSOR
ANSI_SAVE:
        MOV AX,[ANSI_POS]
        MOV [ANSI_SAVED],AX
        MOV BYTE PTR [ANSI_VALID],1
ANSI_EXEC_OK:
        CLC
        RET
ANSI_RESTORE:
        CMP BYTE PTR [ANSI_VALID],0
        JE ANSI_EXEC_OK
        MOV AX,[ANSI_SAVED]
        JMP ANSI_CURSOR
ANSI_SGR_JUMP:
        JMP ANSI_SGR
ANSI_ERASE_JUMP:
        JMP ANSI_ERASE
ANSI_EXEC ENDP

; FM-11 foreground color bits 0..2 (B,R,G). Native attributes provide
; other native attribute bits are preserved. Unsupported SGR values
; are ignored; only foreground and reset are implemented.
ANSI_SGR PROC NEAR
        XOR SI,SI
        XOR CX,CX
        MOV CL,[ANSI_N]
        INC CX
ANSI_SGR_LOOP:
        MOV AL,[ANSI_P+SI]
        OR AL,AL
        JNZ ANSI_SGR_COLOR
        MOV BYTE PTR [ANSI_ATTR],7
        JMP SHORT ANSI_SGR_NEXT
ANSI_SGR_COLOR:
        CMP AL,39
        JNE ANSI_SGR_RANGE
        MOV AL,37
ANSI_SGR_RANGE:
        SUB AL,30
        CMP AL,7
        JA ANSI_SGR_NEXT
        XOR AH,AH
        MOV BX,AX
        MOV AL,[ANSI_COLORS+BX]
        AND BYTE PTR [ANSI_ATTR],38H
        OR [ANSI_ATTR],AL
ANSI_SGR_NEXT:
        INC SI
        LOOP ANSI_SGR_LOOP
        MOV AL,1BH
        CALL DWORD PTR CS:[HWOUT]
        JC ANSI_SGR_DONE
        MOV AL,'G'
        CALL DWORD PTR CS:[HWOUT]
        JC ANSI_SGR_DONE
        MOV AL,[ANSI_ATTR]
        CALL DWORD PTR CS:[HWOUT]
ANSI_SGR_DONE:
        RET
ANSI_SGR ENDP

; 20h filled character rectangle with attribute and glyph erase.
; BX=start col:row, DX=end col:row. No cursor movement.
ANSI_FILL PROC NEAR
        MOV AL,[ANSI_ATTR]
        MOV [ANSI_RECT],AL
        MOV [ANSI_RECT+3],BH
        MOV [ANSI_RECT+5],BL
        MOV [ANSI_RECT+7],DH
        MOV [ANSI_RECT+9],DL
        MOV SI,OFFSET ANSI_RECT
        MOV CX,11
        MOV AX,0020H
        CALL DWORD PTR CS:[JP_CALL]
        RET
ANSI_FILL ENDP

ANSI_ERASE PROC NEAR
        MOV CL,[ANSI_P]
        CMP CL,2
        JBE ANSI_J13
        JMP NEAR PTR ANSI_ERASE_OK
ANSI_J13:
        CMP AL,'J'
        JE ANSI_ERASE_SCREEN
        MOV BX,[ANSI_POS]
        MOV DX,BX
        CMP CL,0
        JE ANSI_LINE_END
        XOR BH,BH
        CMP CL,1
        JE ANSI_LINE_FILL
ANSI_LINE_END:
        MOV DH,[ANSI_COLS]
        DEC DH
ANSI_LINE_FILL:
        JMP ANSI_FILL
ANSI_ERASE_SCREEN:
        CMP CL,2
        JE ANSI_ERASE_ALL
        MOV BX,[ANSI_POS]
        MOV DX,BX
        CMP CL,1
        JE ANSI_SCREEN_BEGIN
        MOV DH,[ANSI_COLS]
        DEC DH
        CALL ANSI_FILL
        JC ANSI_ERASE_DONE
        MOV BX,[ANSI_POS]
        INC BL
        CMP BL,[ANSI_ROWS]
        JAE ANSI_ERASE_OK
        XOR BH,BH
        JMP SHORT ANSI_SCREEN_END
ANSI_SCREEN_BEGIN:
        XOR BH,BH
        CALL ANSI_FILL
        JC ANSI_ERASE_DONE
        MOV DX,[ANSI_POS]
        OR DL,DL
        JZ ANSI_ERASE_OK
        DEC DL
        MOV DH,[ANSI_COLS]
        DEC DH
        XOR BX,BX
        JMP ANSI_FILL
ANSI_ERASE_ALL:
        XOR BX,BX
ANSI_SCREEN_END:
        MOV DH,[ANSI_COLS]
        DEC DH
        MOV DL,[ANSI_ROWS]
        DEC DL
        CALL ANSI_FILL
        JC ANSI_ERASE_DONE
        CMP BYTE PTR [ANSI_P],2
        JNE ANSI_ERASE_OK
        ; DOS ANSI.SYS CLS convention: erase and home.
        XOR AX,AX
        JMP ANSI_CURSOR
ANSI_ERASE_OK:
        CLC
ANSI_ERASE_DONE:
        RET
ANSI_ERASE ENDP
