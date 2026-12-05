; FM-11 MS-DOS 2.11 OEM device drivers. Loaded at 0400:0000.
; Hardware entry points occupy a separate fixed segment 0580h.
EXTRN SYSINIT:FAR
EXTRN CURRENT_DOS_LOCATION:WORD, FINAL_DOS_LOCATION:WORD
EXTRN MEMORY_SIZE:WORD, DEVICE_LIST:DWORD, DEFAULT_DRIVE:BYTE
PUBLIC RE_INIT
HWSEG EQU 0580H
BIOSSEG EQU 0400H
CODE SEGMENT PARA PUBLIC 'BIOS'
ASSUME CS:CODE,DS:CODE
        JMP HWINIT
CONDEV  DW AUXDEV,BIOSSEG,8003H,STRATEGY,CONINT
        DB 'CON     '
AUXDEV  DW PRNDEV,BIOSSEG,8000H,STRATEGY,AUXINT
        DB 'AUX     '
PRNDEV  DW CLKDEV,BIOSSEG,8000H,STRATEGY,PRNINT
        DB 'PRN     '
CLKDEV  DW DSKDEV,BIOSSEG,8008H,STRATEGY,CLKINT
        DB 'CLOCK   '
DSKDEV  DW -1,-1,0000H,STRATEGY,DSKINT
        DB 3,7 DUP(0)
REQPTR DD 0
KIND DB 0
KEYVALID DB 0,0
KEYBYTE DB 0,0
CLOCKDATA DB 0,0,0,0,0,0
BPB DW 512
    DB 1
    DW 57
    DB 2
    DW 64,640
    DB 0F9H
    DW 2
BPBHD DW 512
    DB 1
    DW 57
    DB 2
    DW 64,1989
    DB 0F9H
    DW 6
BPBHDD DW 512
    DB 8
    DW 57
    DB 2
    DW 128,20160
    DB 0F8H
    DW 8
BPBTAB DW BPB,BPBHD,BPBHDD
MEDIATAB DB 0,1,2
BOOTMEDIA DB 0
ACTMEDIA DB 0
ACTTOTAL DW 640
HWREAD DD 05800000H
HWWRITE DD 05800004H
HWREADPAIR DD 05800031H
HWWRITEPAIR DD 05800035H
HWOUT DD 05800008H
HWIN DD 0580000CH
SOUT DD 05800010H
SIN DD 05800014H
RAMDETECT DD 05800018H
IF DIAGNOSTICS
OLD21 DD 0
ENDIF
STRATEGY PROC FAR
        MOV WORD PTR CS:[REQPTR],BX
        MOV WORD PTR CS:[REQPTR+2],ES
        RET
STRATEGY ENDP
CONINT PROC FAR
        MOV BYTE PTR CS:[KIND],0
        JMP DISPATCH
CONINT ENDP
AUXINT PROC FAR
        MOV BYTE PTR CS:[KIND],1
        JMP DISPATCH
AUXINT ENDP
PRNINT PROC FAR
        MOV BYTE PTR CS:[KIND],2
        JMP DISPATCH
PRNINT ENDP
CLKINT PROC FAR
        MOV BYTE PTR CS:[KIND],3
        JMP DISPATCH
CLKINT ENDP
DSKINT PROC FAR
        MOV BYTE PTR CS:[KIND],4
        JMP DISPATCH
DSKINT ENDP
DISPATCH PROC FAR
        PUSHF
        PUSH AX
        PUSH BX
        PUSH CX
        PUSH DX
        PUSH SI
        PUSH DI
        PUSH BP
        PUSH DS
        PUSH ES
        PUSH CS
        POP DS
        CLD
        LES BX,[REQPTR]
        MOV WORD PTR ES:[BX+3],0100H
        MOV AL,ES:[BX+2]
        CMP AL,0
        JE JLOCAL1
        JMP NOTINIT
JLOCAL1:
        JMP INITDEV
NOTINIT:
IF DIAGNOSTICS
        CALL TRACE_REQ_IN
ENDIF
        CMP BYTE PTR [KIND],4
        JE JLOCAL2
        JMP CHARDEV
JLOCAL2:
        JMP BLOCKDEV
CHARDEV:
        CMP BYTE PTR [KIND],3
        JE JLOCAL3
        JMP NOTCLOCK
JLOCAL3:
        JMP CLOCKDEV
NOTCLOCK:
        CMP AL,4
        JNE JLOCAL4
        JMP CHREAD
JLOCAL4:
        CMP AL,5
        JNE JLOCAL5
        JMP CHPEEK
JLOCAL5:
        CMP AL,6
        JNE JLOCAL6
        JMP CHSTATUS
JLOCAL6:
        CMP AL,7
        JNE JLOCAL7
        JMP CHFLUSH
JLOCAL7:
        CMP AL,8
        JNE JLOCAL8
        JMP CHWRITE
JLOCAL8:
        CMP AL,9
        JNE JLOCAL9
        JMP CHWRITE
JLOCAL9:
        CMP AL,10
        JNE JLOCAL10
        JMP CHAROK
JLOCAL10:
        CMP AL,11
        JNE JLOCAL11
        JMP CHAROK
JLOCAL11:
        JMP BADCOMMAND
CHAROK: JMP FINISH
CHREAD:
        CMP BYTE PTR [KIND],2
        JE JLOCAL12
        JMP CRSTART
JLOCAL12:
        JMP BADCOMMAND
CRSTART:
        MOV CX,ES:[BX+18]
        LES DI,ES:[BX+14]
        JCXZ CRDONE
CRLOOP: CALL PEEKKEY
        JNC JLOCAL13
        JMP CRLOOP
JLOCAL13:
        CALL TAKEKEY
        STOSB
        LOOP CRLOOP
CRDONE: JMP FINISH
CHPEEK: CALL PEEKKEY
        JNC JLOCAL14
        JMP CHBUSY
JLOCAL14:
        MOV ES:[BX+13],AL
        JMP FINISH
CHSTATUS:
        CALL PEEKKEY
        JC JLOCAL15
        JMP CHAROK
JLOCAL15:
CHBUSY: OR WORD PTR ES:[BX+3],0200H
        JMP FINISH
CHFLUSH:
        CALL PEEKKEY
        JNC JLOCAL16
        JMP CHAROK
JLOCAL16:
        CALL TAKEKEY
        JMP CHFLUSH
CHWRITE:
        MOV CX,ES:[BX+18]
        LES DI,ES:[BX+14]
        JCXZ CWDONE
CWLOOP: MOV AL,ES:[DI]
        CMP BYTE PTR [KIND],0
        JE JLOCAL17
        JMP CWSERIAL
JLOCAL17:
IF DIAGNOSTICS
        CALL TRACE_CON
ENDIF
        CALL DWORD PTR CS:[HWOUT]
        JMP SHORT CWNEXT
CWSERIAL:
        CALL DWORD PTR CS:[SOUT]
CWNEXT: JC CWERROR
        INC DI
        LOOP CWLOOP
CWDONE: JMP FINISH
CWERROR:
        LES BX,[REQPTR]
        SUB ES:[BX+18],CX
        MOV WORD PTR ES:[BX+3],810AH
        JMP FINISH
CLOCKDEV:
        CMP AL,4
        JNE JLOCAL18
        JMP CLKREAD
JLOCAL18:
        CMP AL,8
        JNE JLOCAL19
        JMP CLKWRITE
JLOCAL19:
        CMP AL,9
        JNE JLOCAL20
        JMP CLKWRITE
JLOCAL20:
        JMP BADCOMMAND
CLKREAD:
        CMP WORD PTR ES:[BX+18],6
        JAE JLOCAL21
        JMP BADCOMMAND
JLOCAL21:
        MOV WORD PTR ES:[BX+18],6
        LES DI,ES:[BX+14]
        MOV SI,OFFSET CLOCKDATA
        MOV CX,6
        REP MOVSB
        JMP FINISH
CLKWRITE:
        CMP WORD PTR ES:[BX+18],6
        JAE JLOCAL22
        JMP BADCOMMAND
JLOCAL22:
        MOV WORD PTR ES:[BX+18],6
        LES DI,ES:[BX+14]
        MOV SI,OFFSET CLOCKDATA
        MOV CX,6
CLKCOPY: MOV AL,ES:[DI]
        MOV [SI],AL
        INC DI
        INC SI
        LOOP CLKCOPY
        JMP FINISH
INITDEV:
        MOV WORD PTR ES:[BX+14],0
        MOV WORD PTR ES:[BX+16],0600H
        CMP BYTE PTR [KIND],4
        JE JLOCAL23
        JMP INITDONE
JLOCAL23:
        MOV BYTE PTR ES:[BX+13],3
        MOV WORD PTR ES:[BX+18],OFFSET BPBTAB
        MOV WORD PTR ES:[BX+20],CS
INITDONE: JMP FINISH
BLOCKDEV:
        CMP BYTE PTR ES:[BX+1],2
        JA JLOCAL24
        JMP BUNITOK
JLOCAL24:
        MOV WORD PTR ES:[BX+3],8101H
        JMP FINISH
BUNITOK:
        PUSH AX
        PUSH SI
        XOR AH,AH
        MOV AL,ES:[BX+1]
        MOV SI,AX
        MOV AL,[MEDIATAB+SI]
        MOV [ACTMEDIA],AL
        SHL SI,1
        MOV SI,[BPBTAB+SI]
        MOV AX,[SI+8]
        MOV [ACTTOTAL],AX
        POP SI
        POP AX
        CMP AL,1
        JNE JLOCAL25
        JMP MEDIA
JLOCAL25:
        CMP AL,2
        JNE JLOCAL26
        JMP BUILDBPB
JLOCAL26:
        CMP AL,4
        JNE JLOCAL27
        JMP BLOCKRW
JLOCAL27:
        CMP AL,8
        JNE JLOCAL28
        JMP BLOCKRW
JLOCAL28:
        CMP AL,9
        JNE JLOCAL29
        JMP BLOCKRW
JLOCAL29:
        JMP BADCOMMAND
MEDIA:  MOV BYTE PTR ES:[BX+14],0
        CMP BYTE PTR [ACTMEDIA],2
        JNE MEDIADONE
        MOV BYTE PTR ES:[BX+14],1
MEDIADONE:
        JMP FINISH
BUILDBPB:
        XOR AH,AH
        MOV AL,ES:[BX+1]
        MOV SI,AX
        SHL SI,1
        MOV SI,[BPBTAB+SI]
        MOV AL,[SI+10]
        MOV ES:[BX+13],AL
        MOV WORD PTR ES:[BX+18],SI
        MOV WORD PTR ES:[BX+20],CS
        JMP FINISH
BLOCKRW:
        MOV AH,AL
        MOV CX,ES:[BX+18]
        MOV DX,ES:[BX+20]
        CMP DX,[ACTTOTAL]
        JB JLOCAL30
        JMP BERR
JLOCAL30:
        MOV AX,[ACTTOTAL]
        SUB AX,DX
        CMP CX,AX
        JBE JLOCAL31
        JMP BERR
JLOCAL31:
        MOV BP,CX
        MOV SI,DX
        LES DI,ES:[BX+14]
        ; Normalize caller buffer so each copy stays in one segment.
        MOV DX,DI
        AND DI,15
        MOV CL,4
        SHR DX,CL
        MOV AX,ES
        ADD AX,DX
        MOV ES,AX
        MOV CX,BP
        JCXZ BDONE
BLOOP:
        MOV AX,SI
        SHL AX,1
        CMP BYTE PTR [ACTMEDIA],2
        JE BSINGLE
        CALL BLOCKPAIR
        JNC BPAIRDONE
        JMP BFAIL
BPAIRDONE:
        ADD DI,512
        JMP SHORT BADVANCE
BSINGLE:
        CALL BLOCKHALF
        JNC JLOCAL32
        JMP BFAIL
JLOCAL32:
        INC AX
        ADD DI,256
        CALL BLOCKHALF
        JNC JLOCAL33
        JMP BFAIL
JLOCAL33:
        ADD DI,256
BADVANCE:
        ; normalize every sector to avoid 64KiB offset wrap.
        MOV DX,ES
        ADD DX,32
        MOV ES,DX
        SUB DI,512
        INC SI
        LOOP BLOOP
BDONE:  JMP FINISH
BFAIL:  LES BX,[REQPTR]
        SUB BP,CX
        MOV ES:[BX+18],BP
        MOV WORD PTR ES:[BX+3],810CH
        JMP FINISH
BERR:   MOV WORD PTR ES:[BX+18],0
        MOV WORD PTR ES:[BX+3],8108H
        JMP FINISH
BADCOMMAND:
        MOV WORD PTR ES:[BX+3],8103H
FINISH:
IF DIAGNOSTICS
        CALL TRACE_REQ_OUT
ENDIF
        POP ES
        POP DS
        POP BP
        POP DI
        POP SI
        POP DX
        POP CX
        POP BX
        POP AX
        POPF
        RET
DISPATCH ENDP
; Save command separately: AX is the LBA during transfers.
BLOCKHALF PROC NEAR
        PUSH DX
        XOR DX,DX
        MOV DL,[ACTMEDIA]
        PUSH BX
        PUSH ES
        LES BX,[REQPTR]
        CMP BYTE PTR ES:[BX+2],4
        POP ES
        POP BX
        JE JLOCAL34
        JMP BWRITE
JLOCAL34:
        CALL DWORD PTR CS:[HWREAD]
        POP DX
        RET
BWRITE: CALL DWORD PTR CS:[HWWRITE]
        POP DX
        RET
BLOCKHALF ENDP
; One 512-byte DOS sector = two adjacent 256-byte physical sectors.
; The resident entry rejects odd LBAs and non-floppy media.
BLOCKPAIR PROC NEAR
        PUSH DX
        XOR DX,DX
        MOV DL,[ACTMEDIA]
        PUSH BX
        PUSH ES
        LES BX,[REQPTR]
        CMP BYTE PTR ES:[BX+2],4
        POP ES
        POP BX
        JNE BPWRITE
        CALL DWORD PTR CS:[HWREADPAIR]
        POP DX
        RET
BPWRITE:
        CALL DWORD PTR CS:[HWWRITEPAIR]
        POP DX
        RET
BLOCKPAIR ENDP
PEEKKEY PROC NEAR
        PUSH SI
        XOR SI,SI
        MOV AL,[KIND]
        CMP AL,1
        JBE JLOCAL35
        JMP PKNONE
JLOCAL35:
        MOV SI,AX
        AND SI,1
        CMP BYTE PTR [KEYVALID+SI],0
        JE JLOCAL36
        JMP PKREADY
JLOCAL36:
        OR SI,SI
        JZ JLOCAL37
        JMP PKSER
JLOCAL37:
        CALL DWORD PTR CS:[HWIN]
        JMP SHORT PKGOT
PKSER:  CALL DWORD PTR CS:[SIN]
PKGOT:  JC PKNONE
        MOV [KEYBYTE+SI],AL
        MOV BYTE PTR [KEYVALID+SI],1
PKREADY: MOV AL,[KEYBYTE+SI]
        CLC
        POP SI
        RET
PKNONE: STC
        POP SI
        RET
PEEKKEY ENDP
TAKEKEY PROC NEAR
        PUSH SI
        XOR SI,SI
        CMP BYTE PTR [KIND],1
        JE JLOCAL38
        JMP TKLOCAL
JLOCAL38:
        INC SI
TKLOCAL: MOV BYTE PTR [KEYVALID+SI],0
        POP SI
        RET
TAKEKEY ENDP
RE_INIT PROC FAR
IF DIAGNOSTICS
        PUSHF
        CLI
        PUSH AX
        PUSH DS
        XOR AX,AX
        MOV DS,AX
        MOV AX,DS:[84H]
        MOV WORD PTR CS:[OLD21],AX
        MOV AX,DS:[86H]
        MOV WORD PTR CS:[OLD21+2],AX
        MOV WORD PTR DS:[84H],OFFSET TRACE21
        MOV DS:[86H],CS
        POP DS
        POP AX
        POPF
ENDIF
        RET
RE_INIT ENDP

IF DIAGNOSTICS
; Direct USART diagnostics. No DOS calls, no changes to request fields.
; TRACE_PUTC preserves AX, BX, CX, DX, SI, DI, BP, DS, ES.
TRACE_PUTC PROC NEAR
        CALL DWORD PTR CS:[SOUT]
        RET
TRACE_PUTC ENDP
TRACE_HEX PROC NEAR
        PUSHF
        PUSH AX
        PUSH BX
        PUSH CX
        MOV BX,AX
        MOV CX,4
TH_LOOP:
        ROL BX,1
        ROL BX,1
        ROL BX,1
        ROL BX,1
        MOV AL,BL
        AND AL,0FH
        ADD AL,'0'
        CMP AL,'9'
        JBE TH_DIGIT
        ADD AL,7
TH_DIGIT:
        CALL TRACE_PUTC
        LOOP TH_LOOP
        MOV AL,' '
        CALL TRACE_PUTC
        POP CX
        POP BX
        POP AX
        POPF
        RET
TRACE_HEX ENDP
TRACE_EOL PROC NEAR
        PUSH AX
        MOV AL,13
        CALL TRACE_PUTC
        MOV AL,10
        CALL TRACE_PUTC
        POP AX
        RET
TRACE_EOL ENDP

; D> cmd lba requested segment offset
; D< cmd lba completed status
TRACE_REQ_IN PROC NEAR
        PUSHF
        PUSH AX
        CMP BYTE PTR [KIND],4
        JNE TRI_DONE
        CMP AL,4
        JE TRI_LOG
        CMP AL,8
        JE TRI_LOG
        CMP AL,9
        JNE TRI_DONE
TRI_LOG:
        MOV AL,'D'
        CALL TRACE_PUTC
        MOV AL,'>'
        CALL TRACE_PUTC
        MOV AL,' '
        CALL TRACE_PUTC
        XOR AX,AX
        MOV AL,ES:[BX+2]
        CALL TRACE_HEX
        MOV AX,ES:[BX+20]
        CALL TRACE_HEX
        MOV AX,ES:[BX+18]
        CALL TRACE_HEX
        MOV AX,ES:[BX+16]
        CALL TRACE_HEX
        MOV AX,ES:[BX+14]
        CALL TRACE_HEX
        CALL TRACE_EOL
TRI_DONE:
        POP AX
        POPF
        RET
TRACE_REQ_IN ENDP

TRACE_REQ_OUT PROC NEAR
        PUSHF
        PUSH AX
        PUSH BX
        PUSH ES
        CMP BYTE PTR CS:[KIND],4
        JNE TRO_DONE
        LES BX,CS:[REQPTR]
        MOV AL,ES:[BX+2]
        CMP AL,4
        JE TRO_LOG
        CMP AL,8
        JE TRO_LOG
        CMP AL,9
        JNE TRO_DONE
TRO_LOG:
        MOV AL,'D'
        CALL TRACE_PUTC
        MOV AL,'<'
        CALL TRACE_PUTC
        MOV AL,' '
        CALL TRACE_PUTC
        XOR AX,AX
        MOV AL,ES:[BX+2]
        CALL TRACE_HEX
        MOV AX,ES:[BX+20]
        CALL TRACE_HEX
        MOV AX,ES:[BX+18]
        CALL TRACE_HEX
        MOV AX,ES:[BX+3]
        CALL TRACE_HEX
        CALL TRACE_EOL
TRO_DONE:
        POP ES
        POP BX
        POP AX
        POPF
        RET
TRACE_REQ_OUT ENDP

; C xxxx: raw byte immediately before FM-11 CHARACTER OUT.
TRACE_CON PROC NEAR
        PUSHF
        PUSH AX
        MOV AL,'C'
        CALL TRACE_PUTC
        MOV AL,' '
        CALL TRACE_PUTC
        POP AX
        PUSH AX
        XOR AH,AH
        CALL TRACE_HEX
        CALL TRACE_EOL
        POP AX
        POPF
        RET
TRACE_CON ENDP

; Intercept WRITE (AH=40h) without rebuilding MSDOS.SYS or COMMAND.COM.
; Simulate the original INT frame for the chained DOS handler. Non-WRITE
; requests tail-chain with their registers, stack and live flags unchanged.
; W> BX CX DS DX; W< AX CX FLAGS. Preserve DOS-returned registers and FLAGS.
TRACE21 PROC FAR
        PUSHF
        CMP AH,40H
        JE T21_WRITE
        POPF
        JMP DWORD PTR CS:[OLD21]
T21_WRITE:
        POPF
        PUSHF
        PUSH AX
        MOV AL,'W'
        CALL TRACE_PUTC
        MOV AL,'>'
        CALL TRACE_PUTC
        MOV AL,' '
        CALL TRACE_PUTC
        MOV AX,BX
        CALL TRACE_HEX
        MOV AX,CX
        CALL TRACE_HEX
        MOV AX,DS
        CALL TRACE_HEX
        MOV AX,DX
        CALL TRACE_HEX
        CALL TRACE_EOL
        POP AX
        POPF
        PUSH BP
        MOV BP,SP
        PUSH WORD PTR SS:[BP+6]
        MOV BP,SS:[BP]
        CALL DWORD PTR CS:[OLD21]
        ; The chained handler IRET returned here with its result flags.
        PUSHF
        PUSH BP
        MOV BP,SP
        PUSH AX
        MOV AL,'W'
        CALL TRACE_PUTC
        MOV AL,'<'
        CALL TRACE_PUTC
        MOV AL,' '
        CALL TRACE_PUTC
        POP AX
        PUSH AX
        CALL TRACE_HEX
        MOV AX,CX
        CALL TRACE_HEX
        MOV AX,SS:[BP+2]
        CALL TRACE_HEX
        CALL TRACE_EOL
        MOV AX,SS:[BP+2]
        MOV SS:[BP+10],AX
        POP AX
        POP BP
        POPF
        ADD SP,2
        IRET
TRACE21 ENDP
ENDIF
HWINIT:
        CLI
        MOV CS:[BOOTMEDIA],AL
        MOV AX,CS
        MOV DS,AX
        CMP BYTE PTR [BOOTMEDIA],0
        JE BOOTBPBOK
        CMP BYTE PTR [BOOTMEDIA],2
        JE BOOTHDD
        MOV WORD PTR [BPBTAB],OFFSET BPBHD
        MOV WORD PTR [BPBTAB+2],OFFSET BPB
        MOV BYTE PTR [MEDIATAB],1
        MOV BYTE PTR [MEDIATAB+1],0
        JMP SHORT BOOTBPBOK
BOOTHDD:
        MOV WORD PTR [BPBTAB],OFFSET BPBHDD
        MOV WORD PTR [BPBTAB+2],OFFSET BPB
        MOV WORD PTR [BPBTAB+4],OFFSET BPBHD
        MOV BYTE PTR [MEDIATAB],2
        MOV BYTE PTR [MEDIATAB+1],0
        MOV BYTE PTR [MEDIATAB+2],1
BOOTBPBOK:
        ; Publish boot-relative drive mapping to the FORMAT OEM extension.
        PUSH ES
        MOV AX,HWSEG
        MOV ES,AX
        MOV AL,[BOOTMEDIA]
        MOV BYTE PTR ES:[28H],AL
        POP ES
        XOR AX,AX
        MOV SS,AX
        MOV SP,3F00H
        MOV AL,16H
        CALL DWORD PTR CS:[HWOUT]
        MOV AL,0BH
        CALL DWORD PTR CS:[HWOUT]
        CALL DWORD PTR CS:[RAMDETECT]
        MOV BX,AX
        MOV AX,SEG SYSINIT
        MOV DS,AX
        ASSUME DS:NOTHING
        MOV WORD PTR [CURRENT_DOS_LOCATION],0600H
        MOV WORD PTR [FINAL_DOS_LOCATION],0600H
        MOV WORD PTR [MEMORY_SIZE],BX
        MOV WORD PTR [DEVICE_LIST],OFFSET CONDEV
        MOV WORD PTR [DEVICE_LIST+2],0400H
        MOV BYTE PTR [DEFAULT_DRIVE],0
        JMP SYSINIT
CODE ENDS
END
