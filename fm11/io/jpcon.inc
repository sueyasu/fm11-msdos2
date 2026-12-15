; JP-2 early-ROM common console. Included in resident CODE.
; All entry points preserve BX,CX,DX,SI,DI,BP,DS,ES.
JP_LEAD DB 0
JP_JIS DW 0
JP_ACTIVE DB 0
JP_GEOMETRY DB 7,80,25,0,25,0,1
JP_RECT DB 0,0,0,0,7,4,47H,0,7,0

JP_INIT PROC NEAR
        PUSH AX
        PUSH BX
        PUSH CX
        PUSH DX
        PUSH SI
        MOV BYTE PTR [JP_LEAD],0
        MOV BYTE PTR [JP_ACTIVE],0
        ; Select native controls explicitly, independently of boot ROM.
        MOV AX,080EH
        CALL DWORD PTR CS:[JP_CALL]
        JC JP_INIT_END
        ; CR and LF are separate DOS controls; enable ordinary wrapping.
        MOV AX,050EH
        CALL DWORD PTR CS:[JP_CALL]
        JC JP_INIT_END
        MOV AX,0D0EH
        CALL DWORD PTR CS:[JP_CALL]
        JC JP_INIT_END
        ; Enable coupled graphics/text scrolling.
        MOV AX,0E0FH
        CALL DWORD PTR CS:[JP_CALL]
        JC JP_INIT_END
        ; 24h reports installed Kanji ROM and 400-line capability.
        MOV AX,0024H
        CALL DWORD PTR CS:[JP_CALL]
        JC JP_INIT_END
        MOV AL,AH
        AND AL,60H
        CMP AL,60H
        JNE JP_INIT_END
        ; Establish full console geometry with PF display disabled.
        ; Clear before printing the DOS banner, not after CONFIG.SYS.
        MOV SI,OFFSET JP_GEOMETRY
        MOV CX,7
        MOV AX,0001H
        CALL DWORD PTR CS:[JP_CALL]
        JC JP_INIT_END
        MOV DX,0FDA0H
        MOV AL,0FFH
        OUT DX,AL
        MOV BYTE PTR [JP_ACTIVE],1
JP_INIT_END:
        POP SI
        POP DX
        POP CX
        POP BX
        POP AX
        RET
JP_INIT ENDP

; Input AL = byte. CF reports device error. A lead is accepted without
; drawing, including when the next byte comes in a later DOS request.
JP_OUT PROC NEAR
        PUSH BX
        PUSH DX
        CMP BYTE PTR [JP_ACTIVE],0
        JNE JP_ENABLED
        JMP JP_ANK
JP_ENABLED:
        MOV BL,[JP_LEAD]
        OR BL,BL
        JZ JP_NEW
        MOV BYTE PTR [JP_LEAD],0
        CMP AL,40H
        JB JP_BADPAIR
        CMP AL,0FCH
        JA JP_BADPAIR
        CMP AL,7FH
        JE JP_BADPAIR
        ; BL lead, AL trail. JIS row in AH, column in AL.
        MOV AH,BL
        CMP AH,0E0H
        JB JP_LOW
        SUB AH,0C1H
        JMP SHORT JP_ROW
JP_LOW: SUB AH,81H
JP_ROW: SHL AH,1
        ADD AH,21H
        CMP AL,9FH
        JB JP_ODD
        INC AH
        SUB AL,7EH
        JMP SHORT JP_CONVERTED
JP_ODD: CMP AL,7FH
        JB JP_ODD_LOW
        DEC AL
JP_ODD_LOW:
        SUB AL,1FH
JP_CONVERTED:
        MOV [JP_JIS],AX
        ; Reject unavailable JIS rows before invoking native output.
        CMP AH,73H
        JBE JP_DRAW
        MOV AL,'?'
        JMP SHORT JP_ANK
JP_BADPAIR:
        PUSH AX
        MOV AL,'?'
        CALL DWORD PTR CS:[HWOUT]
        POP AX
        JC JP_EXIT
JP_NEW:
        CMP AL,81H
        JB JP_ANK
        CMP AL,9FH
        JBE JP_SAVE
        CMP AL,0E0H
        JB JP_ANK
        CMP AL,0EFH
        JA JP_ANK
JP_SAVE:
        MOV [JP_LEAD],AL
        CLC
        JMP SHORT JP_EXIT
JP_ANK:
        CALL DWORD PTR CS:[HWOUT]
JP_EXIT:
        POP DX
        POP BX
        RET

JP_DRAW:
        PUSH CX
        PUSH SI
JP_QUERY:
        MOV AX,000AH
        CALL DWORD PTR CS:[JP_CALL]
        JC JP_DRAW_DONE
        ; AH=column, AL=row. Wrap before a two-cell glyph.
        CMP AH,79
        JB JP_FITS
        CALL JP_NEWLINE
        JC JP_DRAW_DONE
        JMP SHORT JP_QUERY
JP_FITS:
        MOV [JP_RECT],AH
        MOV [JP_RECT+1],AL
        INC AH
        MOV [JP_RECT+2],AH
        MOV [JP_RECT+3],AL
        ; 09h carries two attribute/code records. The first attribute
        ; marks the JIS pair, so the ROM owns the glyph for later erasure.
        MOV DX,0FC85H
        IN AL,DX
        AND AL,3FH
        MOV [JP_RECT+4],AL
        MOV [JP_RECT+8],AL
        OR AL,40H
        MOV [JP_RECT+6],AL
        MOV AX,[JP_JIS]
        MOV [JP_RECT+7],AH
        MOV [JP_RECT+9],AL
        MOV SI,OFFSET JP_RECT
        MOV CX,10
        MOV AX,0009H
        CALL DWORD PTR CS:[JP_CALL]
        ; Preserve error status across cursor restore.
        PUSHF
        MOV AH,[JP_RECT]
        MOV AL,[JP_RECT+1]
        POPF
        JC JP_DRAW_RESTORE
        ADD AH,2
        CMP AH,80
        JB JP_DRAW_POSITION
        MOV AH,78
        CALL FEP_RESTORE_POS
        JC JP_DRAW_DONE
        CALL JP_NEWLINE
        JMP SHORT JP_DRAW_DONE
JP_DRAW_POSITION:
        CALL FEP_RESTORE_POS
        JMP SHORT JP_DRAW_DONE
JP_DRAW_RESTORE:
        CALL FEP_RESTORE_POS
        STC
JP_DRAW_DONE:
        POP SI
        POP CX
        JMP NEAR PTR JP_EXIT
JP_NEWLINE:
        MOV AL,0DH
        CALL DWORD PTR CS:[HWOUT]
        JC JP_NEWLINE_DONE
        MOV AL,0AH
        CALL DWORD PTR CS:[HWOUT]
JP_NEWLINE_DONE:
        RET
JP_OUT ENDP
