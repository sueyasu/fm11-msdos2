; MC6840 timer 2 -> 8259 IRQ0 (INT 08h).
; FM-11 PTM input 9700 Hz; existing emulator uses 194 ticks = 20 ms.
; IRQINIT calls CLOCKINIT with IF clear and DS=CS.
CLOCKINIT PROC NEAR
        PUSH ES
        XOR AX,AX
        MOV ES,AX
        MOV WORD PTR ES:[08H*4],OFFSET CLOCKISR
        MOV WORD PTR ES:[08H*4+2],CS
        POP ES
        ; Mask only IRQ0 while programming. Leave boot timer 1 alone.
        IN AL,1
        OR AL,1
        OUT 1,AL
        MOV DX,0FD39H
        MOV AL,50H              ; CR2, continuous 16-bit, interrupt enabled
        OUT DX,AL
        MOV DX,0FD3CH
        XOR AL,AL
        OUT DX,AL
        INC DX
        MOV AL,194
        OUT DX,AL
        ; Clear any stale timer-2 status using status then MSB read.
        MOV DX,0FD39H
        IN AL,DX
        MOV DX,0FD3CH
        IN AL,DX
        IN AL,1
        AND AL,0FEH
        OUT 1,AL
        RET
CLOCKINIT ENDP

CLOCKISR PROC FAR
        PUSH AX
        PUSH DX
        ; MC6840 acknowledgement: status read followed by counter MSB.
        ; Ignore a stale/spurious PIC request without timer-2 status.
        MOV DX,0FD39H
        IN AL,DX
        TEST AL,2
        JZ CLOCKEOI
        MOV DX,0FD3CH
        IN AL,DX
        CALL CLOCKTICK
CLOCKEOI:
        MOV AL,60H              ; specific EOI for IRQ0
        OUT 0,AL
        POP DX
        POP AX
        IRET
CLOCKISR ENDP

; Uses only AX and flags; CS overrides permit arbitrary interrupted DS.
; No DOS calls, no disk I/O, no changes to driver request/FIFO state.
CLOCKTICK PROC NEAR
        ADD BYTE PTR CS:[CLOCKDATA+4],2
        CMP BYTE PTR CS:[CLOCKDATA+4],100
        JB CLOCKDONE
        SUB BYTE PTR CS:[CLOCKDATA+4],100
        INC BYTE PTR CS:[CLOCKDATA+5]
        CMP BYTE PTR CS:[CLOCKDATA+5],60
        JB CLOCKDONE
        MOV BYTE PTR CS:[CLOCKDATA+5],0
        INC BYTE PTR CS:[CLOCKDATA+2]
        CMP BYTE PTR CS:[CLOCKDATA+2],60
        JB CLOCKDONE
        MOV BYTE PTR CS:[CLOCKDATA+2],0
        INC BYTE PTR CS:[CLOCKDATA+3]
        CMP BYTE PTR CS:[CLOCKDATA+3],24
        JB CLOCKDONE
        MOV BYTE PTR CS:[CLOCKDATA+3],0
        INC WORD PTR CS:[CLOCKDATA]
CLOCKDONE:
        RET
CLOCKTICK ENDP
