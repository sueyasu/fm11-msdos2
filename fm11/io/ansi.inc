; JP-6B common CON-only ANSI subset. No DOS reentry.
; State persists across writes. Native non-CSI escapes are passed through
; with their arguments intact. DBCS trail processing precedes ANSI.
JP_CALL DD 07A00045H
ANSI_STATE DB 0             ; 0 normal, 1 ESC, 2 CSI, 3 discard CSI
ANSI_NATIVE DB 0
ANSI_PRIVATE DB 0
ANSI_DEC_POS DW 0
ANSI_DEC_ATTR DB 7
ANSI_DEC_VALID DB 0
ANSI_REPLY_N DB 0
ANSI_REPLY_POS DB 0
ANSI_REPLY DB 16 DUP(0)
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
        CMP AL,'7'
        JNE ANSI_ESC_NOT7
        CALL ANSI_DEC_SAVE
        JMP ANSI_RETURN
ANSI_ESC_NOT7:
        CMP AL,'8'
        JNE ANSI_ESC_NOT8
        CALL ANSI_DEC_RESTORE
        JMP ANSI_RETURN
ANSI_ESC_NOT8:
        CMP AL,'['
        JNE ANSI_NATIVE_ESC
        MOV BYTE PTR [ANSI_PRIVATE],0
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
        JNE ANSI_EXTJ1
        JMP NEAR PTR ANSI_OK
ANSI_EXTJ1:
        XOR BX,BX
        MOV BL,[ANSI_N]
        CMP AL,'?'
        JNE ANSI_PARAM_NORMAL
        OR BL,[ANSI_P]
        JNZ ANSI_DISCARD
        CMP BYTE PTR [ANSI_PRIVATE],0
        JNE ANSI_DISCARD
        MOV BYTE PTR [ANSI_PRIVATE],1
        JMP ANSI_OK
ANSI_PARAM_NORMAL:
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
        CMP BYTE PTR [ANSI_PRIVATE],0
        JE ANSI_EXEC_PUBLIC
        JMP ANSI_CURSOR_VIS
ANSI_EXEC_PUBLIC:
        CMP AL,'n'
        JNE ANSI_EXEC_NOT_DSR
        JMP ANSI_DSR
ANSI_EXEC_NOT_DSR:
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

; FM-11 foreground bits 0..2 (B,R,G), reverse 08h, intensity 20h.
; Independent background, underline and blink are unsupported.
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
        JMP ANSI_SGR_NEXT
ANSI_SGR_COLOR:
        CMP AL,1
        JNE ANSI_SGR_NOT_BRIGHT
        OR BYTE PTR [ANSI_ATTR],20H
        JMP ANSI_SGR_NEXT
ANSI_SGR_NOT_BRIGHT:
        CMP AL,22
        JNE ANSI_SGR_NOT_NORMAL
        AND BYTE PTR [ANSI_ATTR],0DFH
        JMP ANSI_SGR_NEXT
ANSI_SGR_NOT_NORMAL:
        CMP AL,7
        JNE ANSI_SGR_NOT_REVERSE
        OR BYTE PTR [ANSI_ATTR],8
        JMP ANSI_SGR_NEXT
ANSI_SGR_NOT_REVERSE:
        CMP AL,27
        JNE ANSI_SGR_NOT_FORWARD
        AND BYTE PTR [ANSI_ATTR],0F7H
        JMP ANSI_SGR_NEXT
ANSI_SGR_NOT_FORWARD:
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
        DEC CX
        JZ ANSI_EXTJ2
        JMP NEAR PTR ANSI_SGR_LOOP
ANSI_EXTJ2:
ANSI_SGR ENDP
ANSI_SET_ATTR PROC NEAR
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
ANSI_SET_ATTR ENDP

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
        JNE ANSI_EXTJ5
        JMP NEAR PTR ANSI_ERASE_ALL
ANSI_EXTJ5:
        MOV BX,[ANSI_POS]
        MOV DX,BX
        CMP CL,1
        JE ANSI_SCREEN_BEGIN
        MOV DH,[ANSI_COLS]
        DEC DH
        CALL ANSI_FILL
        JNC ANSI_EXTJ3
        JMP NEAR PTR ANSI_ERASE_DONE
ANSI_EXTJ3:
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

; DEC save/restore distinct from CSI s/u, which save position only.
ANSI_DEC_SAVE PROC NEAR
        CALL ANSI_QUERY
        JC ANSI_DEC_DONE
        MOV AX,[ANSI_POS]
        MOV [ANSI_DEC_POS],AX
        MOV AL,[ANSI_ATTR]
        MOV [ANSI_DEC_ATTR],AL
        MOV BYTE PTR [ANSI_DEC_VALID],1
ANSI_DEC_DONE:
        RET
ANSI_DEC_SAVE ENDP

ANSI_DEC_RESTORE PROC NEAR
        CMP BYTE PTR [ANSI_DEC_VALID],0
        JNE ANSI_DEC_HAVE
        CLC
        RET
ANSI_DEC_HAVE:
        CALL ANSI_QUERY
        JC ANSI_DEC_REST_DONE
        MOV AX,[ANSI_DEC_POS]
        CALL ANSI_CURSOR
        JC ANSI_DEC_REST_DONE
        MOV AL,[ANSI_DEC_ATTR]
        MOV [ANSI_ATTR],AL
        JMP ANSI_SET_ATTR
ANSI_DEC_REST_DONE:
        RET
ANSI_DEC_RESTORE ENDP

; Native flag 0 controls visibility while preserving cursor shape.
ANSI_CURSOR_VIS PROC NEAR
        CMP BYTE PTR [ANSI_N],0
        JNE ANSI_VIS_DONE
        CMP BYTE PTR [ANSI_P],25
        JNE ANSI_VIS_DONE
        CMP AL,'h'
        JE ANSI_VIS_SHOW
        CMP AL,'l'
        JNE ANSI_VIS_DONE
        MOV AX,000EH
        JMP SHORT ANSI_VIS_CALL
ANSI_VIS_SHOW:
        MOV AX,000FH
ANSI_VIS_CALL:
        CALL DWORD PTR CS:[JP_CALL]
        RET
ANSI_VIS_DONE:
        CLC
        RET
ANSI_CURSOR_VIS ENDP

; Reserve worst-case eight bytes. Compact consumed bytes first. Replies
; generated only synchronously by CON writes, consumed before FEP.
ANSI_DSR PROC NEAR
        CMP BYTE PTR [ANSI_P],5
        JE ANSI_DSR_RESERVE
        CMP BYTE PTR [ANSI_P],6
        JE ANSI_EXTJ4
        JMP NEAR PTR ANSI_DSR_DONE
ANSI_EXTJ4:
ANSI_DSR_RESERVE:
        XOR SI,SI
        MOV AL,[ANSI_REPLY_POS]
        XOR AH,AH
        MOV BX,AX
        XOR CX,CX
        MOV CL,[ANSI_REPLY_N]
        SUB CX,BX
        JCXZ ANSI_DSR_SPACE
ANSI_DSR_COMPACT:
        MOV AL,[ANSI_REPLY+BX]
        MOV [ANSI_REPLY+SI],AL
        INC BX
        INC SI
        LOOP ANSI_DSR_COMPACT
ANSI_DSR_SPACE:
        MOV AX,SI
        MOV [ANSI_REPLY_N],AL
        MOV BYTE PTR [ANSI_REPLY_POS],0
        CMP SI,8
        JA ANSI_DSR_DONE
        MOV BYTE PTR [ANSI_REPLY+SI],1BH
        INC SI
        MOV BYTE PTR [ANSI_REPLY+SI],'['
        INC SI
        CMP BYTE PTR [ANSI_P],5
        JNE ANSI_DSR_POSITION
        MOV BYTE PTR [ANSI_REPLY+SI],'0'
        INC SI
        MOV AL,'n'
        JMP SHORT ANSI_DSR_FINAL
ANSI_DSR_POSITION:
        MOV AL,BYTE PTR [ANSI_POS]
        INC AL
        CALL ANSI_DSR_DECIMAL
        MOV BYTE PTR [ANSI_REPLY+SI],';'
        INC SI
        MOV AL,BYTE PTR [ANSI_POS+1]
        INC AL
        CALL ANSI_DSR_DECIMAL
        MOV AL,'R'
ANSI_DSR_FINAL:
        MOV [ANSI_REPLY+SI],AL
        INC SI
        MOV AX,SI
        MOV [ANSI_REPLY_N],AL
ANSI_DSR_DONE:
        CLC
        RET
ANSI_DSR ENDP

; AL=1..80, append decimal without leading zero.
ANSI_DSR_DECIMAL PROC NEAR
        AAM
        OR AH,AH
        JZ ANSI_DSR_ONES
        ADD AH,'0'
        MOV [ANSI_REPLY+SI],AH
        INC SI
ANSI_DSR_ONES:
        ADD AL,'0'
        MOV [ANSI_REPLY+SI],AL
        INC SI
        RET
ANSI_DSR_DECIMAL ENDP

ANSI_REPLY_GET PROC NEAR
        PUSH BX
        XOR BX,BX
        MOV BL,[ANSI_REPLY_POS]
        CMP BL,[ANSI_REPLY_N]
        JAE ANSI_REPLY_EMPTY
        MOV AL,[ANSI_REPLY+BX]
        INC BYTE PTR [ANSI_REPLY_POS]
        POP BX
        CLC
        RET
ANSI_REPLY_EMPTY:
        POP BX
        STC
        RET
ANSI_REPLY_GET ENDP
