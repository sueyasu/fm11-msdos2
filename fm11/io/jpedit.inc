
; JP-3 minimal DBCS-aware standard buffered input. DL=byte capacity,
; DH=bytes used, ES:DI=end of input. DBCS templates disabled.
; TESTKANJ returns NZ for lead, preserving AL.
JP_PAIR:
        PUSH AX
        invoke $STD_CON_INPUT_NO_ECHO
        CMP AL,40H
        JB JP_PAIR_INVALID
        CMP AL,0FCH
        JA JP_PAIR_INVALID
        CMP AL,7FH
        JE JP_PAIR_INVALID
        MOV AH,AL
        POP BP
        PUSH BP
        PUSH AX
        MOV AL,DL
        SUB AL,DH
        CMP AL,2
        POP AX
        POP BP
        JB JP_PAIR_FULL
        ; BP contains the original AX, AH contains the trail.
        XOR BL,BL
        XOR BH,BH
        PUSH AX
        MOV AX,BP
        STOSB
        INC DH
        invoke BUFOUT
        POP AX
        MOV AL,AH
        STOSB
        INC DH
        invoke BUFOUT
        JMP GETCH
JP_PAIR_FULL:
        JMP BUFFUL
JP_PAIR_INVALID:
        POP BP
        ; Reprocess the non-trail byte (e.g. CR or BS), not the lead.
        JMP GOTCH

; Scan from start, never guess whether last byte is a lead or trail.
JP_LAST_WIDTH PROC NEAR
        PUSH CX
        PUSH SI
        PUSH DS
        PUSH ES
        POP DS
        XOR CX,CX
        MOV CL,DH
        MOV SI,DI
        SUB SI,CX
        XOR AL,AL
        JCXZ JP_WIDTH_DONE
JP_WIDTH_LOOP:
        LODSB
        invoke TESTKANJ
        JZ JP_WIDTH_ONE
        CMP CX,2
        JB JP_WIDTH_ONE
        INC SI
        DEC CX
        MOV AL,2
        JMP SHORT JP_WIDTH_NEXT
JP_WIDTH_ONE:
        MOV AL,1
JP_WIDTH_NEXT:
        LOOP JP_WIDTH_LOOP
JP_WIDTH_DONE:
        POP DS
        POP SI
        POP CX
        RET
JP_LAST_WIDTH ENDP

; Preserve ASCII template editing; reject any template containing a lead.
; DS:SI points to template, BL=length. Called before editing/reediting.
JP_CHECK_TEMPLATE PROC NEAR
        PUSH AX
        PUSH CX
        PUSH SI
        XOR CX,CX
        MOV CL,BL
        JCXZ JP_TEMPLATE_DONE
JP_TEMPLATE_LOOP:
        LODSB
        invoke TESTKANJ
        JNZ JP_TEMPLATE_DROP
        LOOP JP_TEMPLATE_LOOP
        JMP SHORT JP_TEMPLATE_DONE
JP_TEMPLATE_DROP:
        XOR BL,BL
JP_TEMPLATE_DONE:
        POP SI
        POP CX
        POP AX
        RET
JP_CHECK_TEMPLATE ENDP
