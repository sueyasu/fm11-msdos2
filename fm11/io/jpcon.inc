; JP-2 early-ROM common console. Included in resident CODE.
; All entry points preserve BX,CX,DX,SI,DI,BP,DS,ES.
JP_LEAD DB 0
JP_JIS DW 0
JP_ACTIVE DB 0
JP_GEOMETRY DB 7,80,25,0,25,0,1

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
        MOV AX,000AH
        CALL DWORD PTR CS:[JP_CALL]
        JC JP_EXIT
        ; AH=column, AL=row. Only 80-column boot console supported.
        CMP AH,79
        JB JP_FITS
        MOV AL,0DH
        CALL DWORD PTR CS:[HWOUT]
        JC JP_EXIT
        MOV AL,0AH
        CALL DWORD PTR CS:[HWOUT]
        JC JP_EXIT
JP_FITS:
        MOV AX,[JP_JIS]
        MOV BL,AL
        MOV AL,34H
        CALL DWORD PTR CS:[JP_CALL]
        JC JP_EXIT
        ; Stock Japanese CP/M-86 consumes two transparent placeholders.
        MOV AL,20H
        CALL DWORD PTR CS:[HWOUT]
        JC JP_EXIT
        MOV AL,20H
        CALL DWORD PTR CS:[HWOUT]
        JMP SHORT JP_EXIT
JP_OUT ENDP
