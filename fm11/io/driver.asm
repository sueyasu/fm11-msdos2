; FM-11 MS-DOS 2.11 OEM device drivers. Loaded at 0400:0000.
; Hardware entry points occupy a separate fixed segment 07a0h.
EXTRN SYSINIT:FAR
EXTRN CURRENT_DOS_LOCATION:WORD, FINAL_DOS_LOCATION:WORD
EXTRN MEMORY_SIZE:WORD, DEVICE_LIST:DWORD, DEFAULT_DRIVE:BYTE
EXTRN BUFFERS:BYTE
PUBLIC RE_INIT
HWSEG EQU 07A0H
BIOSSEG EQU 0400H
CODE SEGMENT PARA PUBLIC 'BIOS'
ASSUME CS:CODE,DS:CODE
        JMP NEAR PTR HWINIT
        ; Fixed far-call gateway at 0400:0003 for DOS blocking input loops.
        JMP NEAR PTR WAITDEVICE
CONDEV  DW AUXDEV,BIOSSEG,8003H,STRATEGY,CONINT
        DB 'CON     '
AUXDEV  DW PRNDEV,BIOSSEG,8000H,STRATEGY,AUXINT
        DB 'AUX     '
PRNDEV  DW CLKDEV,BIOSSEG,8000H,STRATEGY,PRNINT
        DB 'PRN     '
CLKDEV  DW DSKDEV,BIOSSEG,8008H,STRATEGY,CLKINT
        DB 'CLOCK   '
DSKDEV  DW -1,-1,0000H,STRATEGY,DSKINT
        DB 12,7 DUP(0)
REQPTR DD 0
KIND DB 0
KEYVALID DB 0,0
KEYBYTE DB 0,0
; One producer (ISR) and one consumer (DOS), 63 usable bytes each.
IRQEN DB 0,0
IRQHEAD DB 0,0
IRQTAIL DB 0,0
; DOS CLOCK record: days since 1980, minute, hour, hundredth, second.
CLOCKDATA DB 0,0,0,0,0,0
BPB DW 512
    DB 1
    DW 73
    DB 2
    DW 64,640
    DB 0F9H
    DW 2
BPBHD DW 512
    DB 2
    DW 74
    DB 2
    DW 64,2464
    DB 0F9H
    DW 4
BPBHDD DW 512
    DB 8
    DW 73
    DB 2
    DW 128,0
    DB 0F8H
    DW 12
 ; Explicit word fixups: MASM 1.25/LINK truncates repeated relocatable
; DUP(OFFSET ...) entries when the target crosses 00FFh.
BPBTAB DW OFFSET BPB,OFFSET BPB,OFFSET BPB,OFFSET BPB
       DW OFFSET BPBHD,OFFSET BPBHD,OFFSET BPBHD,OFFSET BPBHD
       DW OFFSET BPBHDD,OFFSET HPBPB1,OFFSET HPBPB2,OFFSET HPBPB3
; Four independent 13-byte BPBs, initially unavailable (total=0).
HPBPB1 DB 13 DUP(0)
HPBPB2 DB 13 DUP(0)
HPBPB3 DB 13 DUP(0)
HPBASE DW 8 DUP(0) ; physical LBA low/high for each slot
HPMODE DB 0 ; 0 unavailable, 1 legacy, 2 partitioned
HWRAWREAD DD 07A00049H
HWRAWWRITE DD 07A0004DH
HWQUERY DD 07A00051H
IRQFIFO DB 128 DUP(0)
BOOTMEDIA DB 0
BOOTPART DB 0
BOOTUNIT DB 0
ACTUNIT DB 0
ACTMEDIA DB 0
; Last block failure as an MS-DOS device error code, for BFAIL.
DISKERR DB 12
ACTTOTAL DW 640
HWREAD DD 07A00000H
HWWRITE DD 07A00004H
HWREADRUN DD 07A00039H
HWWRITERUN DD 07A0003DH
HWOUT DD 07A00008H
HWIN DD 07A0000CH
SOUT DD 07A00010H
SIN DD 07A00014H
RAMDETECT DD 07A00018H
SUBCALL DD 07A00041H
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
        CALL WAITKIND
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
IF JAPANESE
        CMP BYTE PTR [KIND],0
        JNE FLUSH_RAW
        PUSHF
        CLI
        MOV BYTE PTR [KEYVALID],0
        MOV BYTE PTR [ANSI_REPLY_N],0
        MOV BYTE PTR [ANSI_REPLY_POS],0
        MOV BYTE PTR [FEP_LEN],0
        MOV BYTE PTR [FEP_READING],0
        MOV BYTE PTR [FEP_OKURI_KEY],0
        MOV BYTE PTR [FEP_OKURI_POS],0
        MOV BYTE PTR [FEP_CODE_N],0
        MOV BYTE PTR [FEP_COMP_LEN],0
        CALL SKK_CANCEL
        MOV BYTE PTR [FEP_POS],0
        MOV BYTE PTR [FEP_COUNT],0
        MOV AL,[IRQHEAD]
        MOV [IRQTAIL],AL
        POPF
        CMP BYTE PTR [IRQEN],0
        JNE FLUSH_CON_DONE
FLUSH_POLL:
        CALL DWORD PTR CS:[HWIN]
        JNC FLUSH_POLL
FLUSH_CON_DONE:
        CALL FEP_STATUS_DRAW
        JMP CHAROK
FLUSH_RAW:
ENDIF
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
        CALL ANSI_OUT
        JMP SHORT CWNEXT
CWSERIAL:
        CALL DWORD PTR CS:[SOUT]
CWNEXT: JC CWERROR
        INC DI
        LOOP CWLOOP
CWDONE:
IF JAPANESE
        CMP BYTE PTR [KIND],0
        JNE CWFINISH
        CMP BYTE PTR [FEP_STATUS_DIRTY],0
        JE CWFINISH
        CMP BYTE PTR [JP_LEAD],0
        JNE CWFINISH
        CALL FEP_STATUS_DRAW
CWFINISH:
ENDIF
        JMP FINISH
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
        JMP BADLENGTH
JLOCAL21:
        MOV WORD PTR ES:[BX+18],6
        LES DI,ES:[BX+14]
        MOV SI,OFFSET CLOCKDATA
        MOV CX,6
        PUSHF
        CLI
        REP MOVSB
        POPF
        JMP FINISH
CLKWRITE:
        CMP WORD PTR ES:[BX+18],6
        JAE JLOCAL22
        JMP BADLENGTH
JLOCAL22:
        MOV WORD PTR ES:[BX+18],6
        LES DI,ES:[BX+14]
        MOV SI,OFFSET CLOCKDATA
        MOV CX,6
        PUSHF
        CLI
CLKCOPY: MOV AL,ES:[DI]
        MOV [SI],AL
        INC DI
        INC SI
        LOOP CLKCOPY
        POPF
        JMP FINISH
INITDEV:
        MOV WORD PTR ES:[BX+14],0
        MOV WORD PTR ES:[BX+16],0840H
        CMP BYTE PTR [KIND],4
        JE JLOCAL23
        JMP INITDONE
JLOCAL23:
        MOV BYTE PTR ES:[BX+13],12
        MOV WORD PTR ES:[BX+18],OFFSET BPBTAB
        MOV WORD PTR ES:[BX+20],CS
INITDONE: JMP FINISH
BLOCKDEV:
        CMP BYTE PTR ES:[BX+1],11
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
        MOV [ACTUNIT],AL
        SHR AL,1
        SHR AL,1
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
        OR CX,CX
        JNZ BLOOP
        JMP BDONE
BLOOP:
        ; CX = remaining DOS sectors, SI = current logical LBA.
        ; Clip to 4 KiB bounce capacity and the current floppy side.
        MOV BX,CX
        CMP BX,8
        JBE BRLIMIT
        MOV BX,8
BRLIMIT:
        CMP BYTE PTR [ACTMEDIA],2
        JE BRREADY
        MOV AX,SI
        XOR DX,DX
        PUSH CX
        MOV CX,8
        CMP BYTE PTR [ACTMEDIA],0
        JE BRDIV
        MOV CX,16
BRDIV:  DIV CX
        SUB CX,DX
        CMP BX,CX
        JBE BRCLIPPED
        MOV BX,CX
BRCLIPPED:
        POP CX
BRREADY:
        PUSH CX
        MOV CX,BX
        MOV AX,SI
        CALL BLOCKRUN
        POP CX
        JNC BRDONE
        JMP BFAIL
BRDONE:
        ADD SI,BX
        SUB CX,BX
        ; Normalize caller pointer: 512 bytes = 32 paragraphs.
        MOV AX,BX
        MOV DL,5
        PUSH CX
        MOV CL,DL
        SHL AX,CL
        POP CX
        MOV DX,ES
        ADD DX,AX
        MOV ES,DX
        OR CX,CX
        JZ BDONE
        JMP BLOOP
BDONE:  JMP FINISH
BFAIL:  LES BX,[REQPTR]
        SUB BP,CX
        MOV ES:[BX+18],BP
        ; Report the cause recorded by VOLIO / the hardware layer
        ; (0067h) instead of collapsing every failure to general.
        MOV AL,[DISKERR]
        XOR AH,AH
        OR AX,8100H
        MOV ES:[BX+3],AX
        JMP FINISH
BERR:   MOV WORD PTR ES:[BX+18],0
        MOV WORD PTR ES:[BX+3],8108H
        JMP FINISH
BADCOMMAND:
        MOV WORD PTR ES:[BX+3],8103H
        JMP FINISH
BADLENGTH:
        MOV WORD PTR ES:[BX+3],8105H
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
 ; AX=logical LBA, CX=logical run length, ES:DI=normalized buffer.
BLOCKRUN PROC NEAR
        PUSH DX
        XOR DX,DX
        MOV DL,[ACTUNIT]
        PUSH BX
        PUSH ES
        LES BX,[REQPTR]
        CMP BYTE PTR ES:[BX+2],4
        POP ES
        POP BX
        JNE BRWRITE
        CALL VOLREAD
        POP DX
        RET
BRWRITE:
IF JAPANESE
        CALL SKK_CACHE_UNIT
ENDIF
        CALL VOLWRITE
        POP DX
        RET
BLOCKRUN ENDP

; AX=volume-relative 512-byte LBA, DL=unit, CX=count, ES:DI=buffer.
; All registers preserved, including SI for DOS and SKK cache tags.
VOLREAD PROC NEAR
        PUSH BP
        XOR BP,BP
        CALL VOLIO
        POP BP
        RET
VOLREAD ENDP
VOLWRITE PROC NEAR
        PUSH BP
        MOV BP,1
        CALL VOLIO
        POP BP
        RET
VOLWRITE ENDP
VOLIO PROC NEAR
        MOV BYTE PTR [DISKERR],12
        PUSH AX
        PUSH BX
        PUSH SI
        PUSH DX
        CMP DL,8
        JAE VO_NEAR0_1
        JMP VOFLOPPY
VO_NEAR0_1:
        CMP DL,11
        JBE VO_NEAR1_1
        JMP VOUNIT
VO_NEAR1_1:
        PUSH ES
        MOV BX,HWSEG
        MOV ES,BX
        CMP BYTE PTR ES:[5AH],0
        POP ES
        JE VO_NEAR2_1
        JMP VOSTALE
VO_NEAR2_1:
        XOR DH,DH
        MOV BX,DX
        SHL BX,1
        CMP BYTE PTR [HPABSENT+BX-16],0
        JE VO_NEAR3_1
        JMP VOABSENT
VO_NEAR3_1:
        MOV SI,[BPBTAB+BX]
        MOV BX,[SI+8]
        SUB BX,AX
        JNC VO_NEAR4_1
        JMP VORANGE
VO_NEAR4_1:
        CMP CX,BX
        JBE VO_NEAR5_1
        JMP VORANGE
VO_NEAR5_1:
        OR CX,CX
        JNZ VO_NEAR6_1
        JMP VORANGE
VO_NEAR6_1:
        XOR SI,SI
        SHL AX,1
        RCL SI,1
        SUB DL,8
        MOV BX,DX
        SHL BX,1
        SHL BX,1
        ADD AX,[HPBASE+BX]
        ADC SI,[HPBASE+BX+2]
        JNC VO_NEAR4_2
        JMP VORANGE
VO_NEAR4_2:
        OR BP,BP
        JNZ VOWRITE
        CALL DWORD PTR CS:[HWRAWREAD]
        JMP VODONE
VOWRITE:
        CALL DWORD PTR CS:[HWRAWWRITE]
        JMP VODONE
VOFLOPPY:
        CMP DL,4
        JB VOMINI
        MOV BX,2464
        SUB BX,AX
        JNC VO_NEAR4_3
        JMP VORANGE
VO_NEAR4_3:
        CMP CX,BX
        JBE VO_NEAR5_2
        JMP VORANGE
VO_NEAR5_2:
        CMP CX,1
        JB VORANGE
        CMP CX,8
        JBE VO_NEAR5_3
        JMP VORANGE
VO_NEAR5_3:
        CALL HDVOLIO
        JMP VODONE
VOMINI:
        SHL AX,1
        OR BP,BP
        JNZ VOFWRITE
        CALL DWORD PTR CS:[HWREADRUN]
        JMP VODONE
VOFWRITE:
        CALL DWORD PTR CS:[HWWRITERUN]
        JMP VODONE
VOUNIT: MOV BYTE PTR [DISKERR],1
        JMP SHORT VOFAIL
VOABSENT:
        MOV BYTE PTR [DISKERR],1
        JMP SHORT VOFAIL
VORANGE:
        MOV BYTE PTR [DISKERR],8
        JMP SHORT VOFAIL
VOSTALE:
        MOV BYTE PTR [DISKERR],12
VOFAIL: STC
        JMP SHORT VOPOP
VODONE: JNC VOPOP
        ; Hardware failure: adopt its cause code (07A0:0067h).
        PUSH BX
        PUSH ES
        MOV BX,HWSEG
        MOV ES,BX
        MOV BL,ES:[67H]
        MOV [DISKERR],BL
        POP ES
        POP BX
        STC
VOPOP:  POP DX
        POP SI
        POP BX
        POP AX
        RET
VOLIO ENDP

; 2HD native 1024-byte sectors; DOS sees 512-byte logical records.
; AX=logical LBA, CX=count (1..8), DL=unit, BP=write flag.
; Physical scratch 0000:3000..33FF is below IO.SYS (HPINIT also
; uses it during cold boot). Hardware DMA bounce remains at 02000.
HDVOLIO PROC NEAR
        PUSH CX
        PUSH DI
        PUSH ES
        MOV SI,AX
HDV_LOOP:
        TEST SI,1
        JNZ HDV_HALF
        CMP CX,2
        JB HDV_HALF
        ; Full aligned physical sector: transfer directly, no pre-read.
        MOV AX,SI
        PUSH CX
        MOV CX,1
        CALL HDV_XFER
        POP CX
        JNC HDV_FULL_OK
        JMP HDV_FAIL
HDV_FULL_OK:
        ADD SI,2
        ADD DI,1024
        SUB CX,2
        JMP SHORT HDV_NEXT
HDV_HALF:
        ; Read the complete physical sector before copying one half.
        PUSH ES
        PUSH DI
        PUSH CX
        XOR AX,AX
        MOV ES,AX
        MOV DI,3000H
        MOV AX,SI
        AND AX,0FFFEH
        MOV CX,1
        CALL DWORD PTR CS:[HWREADRUN]
        POP CX
        POP DI
        POP ES
        JNC HDV_READ_OK
        JMP HDV_FAIL
HDV_READ_OK:
        PUSH DS
        PUSH ES
        PUSH SI
        PUSH DI
        PUSH CX
        TEST SI,1
        MOV SI,3000H
        JZ HDV_FIRST
        ADD SI,512
HDV_FIRST:
        XOR AX,AX
        MOV DS,AX
        OR BP,BP
        JZ HDV_COPY
        ; Write half: user -> scratch, preserving the other half.
        XCHG SI,DI
        PUSH DS
        PUSH ES
        POP DS
        POP ES
HDV_COPY:
        MOV CX,256
        CLD
        REP MOVSW
        POP CX
        POP DI
        POP SI
        POP ES
        POP DS
        OR BP,BP
        JZ HDV_HALF_DONE
        PUSH ES
        PUSH DI
        PUSH CX
        XOR AX,AX
        MOV ES,AX
        MOV DI,3000H
        MOV AX,SI
        AND AX,0FFFEH
        MOV CX,1
        CALL DWORD PTR CS:[HWWRITERUN]
        POP CX
        POP DI
        POP ES
        JC HDV_FAIL
HDV_HALF_DONE:
        INC SI
        ADD DI,512
        DEC CX
HDV_NEXT:
        OR CX,CX
        JZ HDV_SUCCESS
        JMP HDV_LOOP
HDV_SUCCESS:
        CLC
        JMP SHORT HDV_POP
HDV_FAIL:
        STC
HDV_POP:
        POP ES
        POP DI
        POP CX
        RET
HDVOLIO ENDP
HDV_XFER PROC NEAR
        OR BP,BP
        JNZ HDV_WRITE
        CALL DWORD PTR CS:[HWREADRUN]
        RET
HDV_WRITE:
        CALL DWORD PTR CS:[HWWRITERUN]
        RET
HDV_XFER ENDP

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
        JNZ PKRAW
        CALL ANSI_REPLY_GET
        JNC PKGOT
IF JAPANESE
        CALL FEP_READ
        JMP SHORT PKGOT
ENDIF
PKRAW:
        CMP BYTE PTR [IRQEN+SI],0
        JE PKPOLL
        CALL FIFOGET
        JMP SHORT PKGOT
PKPOLL:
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

; DS=driver segment, SI=0 (CON) or 1 (AUX).
; Consumer publishes tail after reading. IRQ cannot overwrite occupied slot.
FIFOGET PROC NEAR
        PUSH BX
        XOR BX,BX
        MOV BL,[IRQTAIL+SI]
        CMP BL,[IRQHEAD+SI]
        JE FGETEMPTY
        PUSH BX
        OR SI,SI
        JZ FGETLOCAL
        ADD BX,64
FGETLOCAL:
        MOV AL,[IRQFIFO+BX]
        POP BX
        INC BL
        AND BL,63
        MOV [IRQTAIL+SI],BL
        POP BX
        CLC
        RET
FGETEMPTY:
        POP BX
        STC
        RET
FIFOGET ENDP

; AL=received byte, SI=source. ISR only; drop newest on overflow.
FIFOPUT PROC NEAR
        XOR BX,BX
        MOV BL,[IRQHEAD+SI]
        MOV AH,BL
        INC AH
        AND AH,63
        CMP AH,[IRQTAIL+SI]
        JE FPUTDONE
        OR SI,SI
        JZ FPUTLOCAL
        ADD BX,64
FPUTLOCAL:
        MOV [IRQFIFO+BX],AL
        MOV [IRQHEAD+SI],AH
FPUTDONE:
        RET
FIFOPUT ENDP

; Only blocking reads call these routines. Status/peek never waits here.
WAITKIND PROC NEAR
        PUSH SI
        XOR SI,SI
        CMP BYTE PTR [KIND],0
        JE WKGO
        INC SI
WKGO:   CALL WAITFIFO
        POP SI
        RET
WAITKIND ENDP

; Far kernel entry receives DS:SI = actual device header, not a handle.
; No IRQ wait for redirected files, third-party devices or polling fallback.
WAITDEVICE PROC FAR
        PUSHF
        PUSH AX
        PUSH SI
        PUSH DS
        MOV AX,DS
        CMP AX,CS:[BIOSSEG_VALUE]
        JNE WDRETURN
        CMP SI,OFFSET CONDEV
        JE WDLOCAL
        CMP SI,OFFSET AUXDEV
        JNE WDRETURN
        MOV SI,1
        JMP SHORT WDGO
WDLOCAL:
        XOR SI,SI
WDGO:
        PUSH CS
        POP DS
        CALL WAITFIFO
WDRETURN:
        POP DS
        POP SI
        POP AX
        POPF
        RET
WAITDEVICE ENDP
BIOSSEG_VALUE DW BIOSSEG

WAITFIFO PROC NEAR
        PUSHF
        PUSH AX
        CLI
        CMP BYTE PTR [IRQEN+SI],0
        JE WFRETURN
        CMP BYTE PTR [KEYVALID+SI],0
        JNE WFRETURN
        OR SI,SI
        JNZ WFRAW
        MOV AL,[ANSI_REPLY_POS]
        CMP AL,[ANSI_REPLY_N]
        JB WFRETURN
IF JAPANESE
        MOV AL,[FEP_POS]
        CMP AL,[FEP_COUNT]
        JB WFRETURN
ENDIF
WFRAW:
        MOV AL,[IRQHEAD+SI]
        CMP AL,[IRQTAIL+SI]
        JNE WFRETURN
        ; Allow pending IRQs even if the caller entered with IF clear.
        ; Do not HLT: the original emulator cannot resume from HLT on IRQ.
        ; NOP passes the STI interrupt shadow. The following exact
        ; self-exchanges are an optional FM-11 emulator idle hint.
        ; On hardware and other emulators they are ordinary instructions.
        STI
        NOP
        DB 087H,0DBH,087H,0D2H ; XCHG BX,BX / XCHG DX,DX
WFRETURN:
        POP AX
        POPF
        RET
WAITFIFO ENDP

; PIC base 08h; IRQ0 PTM, IRQ3 SUB EVENT, IRQ4 USART receive.
; Call with interrupts disabled during cold boot. Keep other PIC mask bits.
IRQINIT PROC NEAR
        PUSH ES
        XOR AX,AX
        MOV ES,AX
        MOV WORD PTR ES:[0BH*4],OFFSET LOCALISR
        MOV WORD PTR ES:[0BH*4+2],CS
        MOV WORD PTR ES:[0CH*4],OFFSET SERIALISR
        MOV WORD PTR ES:[0CH*4+2],CS
        POP ES
        MOV DX,0FD04H
        IN AL,DX
        TEST AL,1
        JZ IQFLAGS
        OUT DX,AL
IQFLAGS:
        ; Select cooked keyboard mapping and asynchronous notifications.
        MOV AX,080EH
        CALL DWORD PTR CS:[SUBCALL]
        JC IQSERIAL
        MOV DX,0FC80H
        IN AL,DX
        OR AL,AL
        JNZ IQSERIAL
        MOV AX,0C0FH
        CALL DWORD PTR CS:[SUBCALL]
        JC IQSERIAL
        MOV DX,0FC80H
        IN AL,DX
        OR AL,AL
        JNZ IQSERIAL
        MOV BYTE PTR [IRQEN],1
        IN AL,1
        AND AL,0F7H
        OUT 1,AL
IQSERIAL:
        ; FD02 is write-only. DOS owns the mask; enable RxRDY, not TxRDY.
        MOV DX,0FD02H
        MOV AL,14H              ; PTM + USART RxRDY; FD02 is write-only
        OUT DX,AL
        MOV BYTE PTR [IRQEN+1],1
        IN AL,1
        AND AL,0EFH
        OUT 1,AL
        CALL CLOCKINIT
        RET
IRQINIT ENDP

        INCLUDE CLOCK.INC

LOCALISR PROC FAR
        PUSH AX
        PUSH BX
        PUSH DX
        PUSH SI
        PUSH DS
        PUSH CS
        POP DS
        MOV DX,0FD04H
        IN AL,DX
        TEST AL,1
        JZ LIEOI
        MOV DX,0FD20H
        IN AL,DX
        MOV AH,AL
        ADD DX,2
        IN AL,DX
        MOV BL,AL
        DEC DX
        IN AL,DX
        ; Preserve the event snapshot before acknowledging ATTENTION.
        ; Match the stock Japanese CP/M-86 ACK and non-specific EOI.
        MOV BH,AL
        MOV DX,0FD04H
        OUT DX,AL
        MOV AL,20H
        OUT 0,AL
        TEST AH,8
        JZ LIDONE
        TEST BH,1
        JNZ LIDONE
        MOV AL,BL
        XOR SI,SI
        CALL FIFOPUT
        JMP SHORT LIDONE
LIEOI:
        MOV AL,20H
        OUT 0,AL
LIDONE:
        POP DS
        POP SI
        POP DX
        POP BX
        POP AX
        IRET
LOCALISR ENDP

SERIALISR PROC FAR
        PUSH AX
        PUSH BX
        PUSH DX
        PUSH SI
        PUSH DS
        PUSH CS
        POP DS
        MOV SI,1
SIRX:
        MOV DX,0FD07H
        IN AL,DX
        TEST AL,2
        JZ SIEOI
        DEC DX
        IN AL,DX
        CALL FIFOPUT
        ; Unclocked USART may hold several bytes under one IRQ edge.
        JMP SHORT SIRX
SIEOI:
        MOV AL,64H
        OUT 0,AL
        POP DS
        POP SI
        POP DX
        POP BX
        POP AX
        IRET
SERIALISR ENDP

RE_INIT PROC FAR
        ; DOSINIT has finished its stack and DPB relocation. Install IRQs
        ; only here, with a private driver data context and saved registers.
        PUSHF
        CLI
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
        CALL IRQINIT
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
IF JAPANESE
        ; Reserved top-of-RAM dictionary cache, outside DOS arena.
FEP_CACHE_SEG DW 0
FEP_CACHE_PARAS DW 0
FEP_RAM_END DW 0
        INCLUDE JPCON.INC
        INCLUDE FEP.INC
        INCLUDE SKK.INC
        INCLUDE FEPSCR.INC
ENDIF
        INCLUDE ANSI.INC

; Cold boot only. MBR entries use 512-byte LBA units.
; Accept only native FAT12 partitions with fixed 73 reserved sectors,
; 4 KiB clusters, 128 root entries and 12 sectors/FAT.
; Invalid or overlapping table disables all HDD volumes.
HPINIT PROC NEAR
        PUSH ES
        XOR AX,AX
        MOV ES,AX
        MOV WORD PTR [BPBHDD+8],0
        CALL DWORD PTR CS:[HWQUERY]
        JNC HPQOK
        JMP HPDONE
HPQOK:
        MOV WORD PTR [HPCAP],BX
        MOV WORD PTR [HPCAP+2],DX
        XOR AX,AX
        XOR SI,SI
        MOV CX,1
        MOV DI,3000H
        CALL DWORD PTR CS:[HWRAWREAD]
        JNC HPMBROK
        JMP HPDONE
HPMBROK:
        CMP WORD PTR ES:[31FEH],0AA55H
        JE HPSIGNED
        CALL HPWHOLE
        JC HPDONEJ
        JMP HPLEGACY
HPSIGNED:
        ; Native legacy sector has FM11DOS OEM name and exact BPB.
        CMP WORD PTR ES:[3003H],4D46H
        JNE HPTABLE
        CMP WORD PTR ES:[3005H],3131H
        JNE HPTABLE
        CMP WORD PTR ES:[3007H],4F44H
        JNE HPTABLE
        CMP WORD PTR ES:[3009H],2053H
        JNE HPTABLE
        CALL HPWHOLE
        JC HPDONEJ
        MOV SI,OFFSET BPBHDD
        MOV DI,300BH
        MOV CX,13
        REPE CMPSB
        JE HPLEGACY
        MOV WORD PTR [BPBHDD+8],0
HPDONEJ: JMP HPDONE
HPLEGACY:
        MOV BYTE PTR [HPMODE],1
        PUSH ES
        MOV AX,HWSEG
        MOV ES,AX
        MOV BYTE PTR ES:[59H],0
        MOV AX,[BPBHDD+8]
        MOV ES:[5FH],AX
        POP ES
        JMP HPDONE
; Whole disk: physical record count fits in 16 bits (<16 MiB).
HPWHOLE:
        CMP WORD PTR [HPCAP+2],0
        JNE HPWHBAD
        MOV AX,WORD PTR [HPCAP]
        SHR AX,1
        MOV [BPBHDD+8],AX
        CLC
        RET
HPWHBAD:
        STC
        RET
HPTABLE:
        MOV BYTE PTR [HPACTIVE],0
        XOR BP,BP
HPENTRY:
        MOV BX,BP
        MOV CL,4
        SHL BX,CL
        ADD BX,31BEH
        MOV AL,ES:[BX+4]
        OR AL,AL
        JNZ HPNONEMPTY
        ; Unused entry must not carry a nonzero LBA/count.
        MOV AX,ES:[BX+8]
        OR AX,ES:[BX+10]
        OR AX,ES:[BX+12]
        OR AX,ES:[BX+14]
        JZ HPNEXTJ
        JMP HPINVALID
HPNEXTJ: JMP HPNEXT
HPNONEMPTY:
        CMP BYTE PTR ES:[BX],0
        JE HPFLAG
        CMP BYTE PTR ES:[BX],80H
        JNE HPFLAGBAD
        INC BYTE PTR [HPACTIVE]
        CMP BYTE PTR [HPACTIVE],1
        JE HPFLAG
HPFLAGBAD: JMP HPINVALID
HPFLAG:
        ; Reject non-FAT12 partitions in this initial native-only format.
        CMP AL,1
        JE HPTYPE
        JMP HPINVALID
HPTYPE:
        CMP WORD PTR ES:[BX+14],0
        JE HPSIZE
        JMP HPINVALID
HPSIZE:
        MOV CX,ES:[BX+12]
        CMP CX,113
        JAE HPMIN
        JMP HPINVALID
HPMIN:
        CMP CX,32768
        JBE HPMAX
        JMP HPINVALID
HPMAX:
        MOV AX,ES:[BX+8]
        MOV DX,ES:[BX+10]
        OR DX,DX
        JNZ HPSTART
        CMP AX,2
        JAE HPSTART
        JMP HPINVALID
HPSTART:
        ; Convert start and exclusive end to physical sectors.
        SHL AX,1
        RCL DX,1
        JNC HPSTARTOK
        JMP HPINVALID
HPSTARTOK:
        MOV SI,BP
        SHL SI,1
        SHL SI,1
        MOV [HPBASE+SI],AX
        MOV [HPBASE+SI+2],DX
        SHL CX,1
        ; 32768 logical sectors yields a physical count of 65536.
        ADD AX,CX
        ADC DX,0
        JC HPINVALIDJ
        CMP WORD PTR ES:[BX+12],32768
        JNE HPEND
        INC DX
        JNZ HPEND
        JMP HPINVALID
HPEND:
        CMP DX,WORD PTR [HPCAP+2]
        JB HPCAPOK
        JA HPINVALIDJ
        CMP AX,WORD PTR [HPCAP]
        JBE HPCAPOK
HPINVALIDJ: JMP HPINVALID
HPCAPOK:
        MOV [HPENDLO],AX
        MOV [HPENDHI],DX
        ; Check against all previously accepted entries.
        XOR DI,DI
HPOVER:
        CMP DI,BP
        JAE HPOVEROK
        MOV BX,DI
        SHL BX,1
        MOV BX,[BPBTAB+BX+16]
        MOV CX,[BX+8]
        OR CX,CX
        JZ HPOVERNEXT
        MOV BX,DI
        SHL BX,1
        SHL BX,1
        MOV AX,[HPBASE+BX]
        MOV DX,[HPBASE+BX+2]
        CMP DX,[HPENDHI]
        JA HPOVERNEXT
        JB HPOVERSECOND
        CMP AX,[HPENDLO]
        JAE HPOVERNEXT
HPOVERSECOND:
        SHL CX,1
        JNC HPOVERADD
        INC DX
HPOVERADD:
        ADD AX,CX
        ADC DX,0
        CMP DX,[HPBASE+SI+2]
        JB HPOVERNEXT
        JA HPINVALIDJ
        CMP AX,[HPBASE+SI]
        JBE HPOVERNEXT
        JMP HPINVALID
HPOVERNEXT:
        INC DI
        JMP SHORT HPOVER
HPOVEROK:
        ; Geometry belongs to the MBR, including unformatted partitions.
        MOV BX,BP
        MOV CL,4
        SHL BX,CL
        MOV AX,ES:[BX+31CAH]
        MOV BX,BP
        SHL BX,1
        MOV DI,[BPBTAB+BX+16]
        PUSH ES
        PUSH DS
        POP ES
        MOV SI,OFFSET HPNATIVE
        MOV CX,13
        REP MOVSB
        MOV [DI-5],AX
        POP ES
        ; Export validated logical sector count for FORMAT.
        PUSH ES
        MOV DX,HWSEG
        MOV ES,DX
        MOV ES:[BX+5FH],AX
        POP ES
HPNEXT:
        INC BP
        CMP BP,4
        JAE HPVALID
        JMP HPENTRY
HPVALID:
        MOV BYTE PTR [HPMODE],2
        JMP SHORT HPDONE
HPINVALID:
        PUSH ES
        MOV AX,HWSEG
        MOV ES,AX
        XOR AX,AX
        MOV DI,5FH
        MOV CX,4
        REP STOSW
        POP ES
        MOV WORD PTR [BPBHDD+8],0
        MOV WORD PTR [HPBPB1+8],0
        MOV WORD PTR [HPBPB2+8],0
        MOV WORD PTR [HPBPB3+8],0
HPDONE:
        ; DOSINIT requires a valid BPB even for absent slots. Use the legacy
        ; geometry as placeholder, but mark absence in a separate bitmap.
        XOR BX,BX
HPPLACE:
        MOV SI,[BPBTAB+BX+16]
        CMP WORD PTR [SI+8],0
        JNE HPPRESENT
        MOV BYTE PTR [HPABSENT+BX],1
        MOV DI,SI
        MOV SI,OFFSET BPBHD
        MOV CX,13
        PUSH ES
        PUSH DS
        POP ES
        REP MOVSB
        POP ES
HPPRESENT:
        ADD BX,2
        CMP BX,8
        JB HPPLACE
        POP ES
        RET
HPINIT ENDP
HPNATIVE DW 512
         DB 8
         DW 0049H
         DB 2
         DW 128,0
         DB 0F8H
         DW 12
HPCAP DD 0
HPACTIVE DB 0
HPENDLO DW 0
HPENDHI DW 0
HPABSENT DB 8 DUP(0)

HWINIT:
        CLI
        MOV CS:[BOOTMEDIA],AL
        MOV CS:[BOOTPART],AH
        MOV AX,CS
        MOV DS,AX
        ; AL=controller; AH=floppy unit or HDD partition marker.
        MOV AL,[BOOTMEDIA]
        SHL AL,1
        SHL AL,1
        MOV AH,[BOOTPART]
        CMP AL,8
        JB HPBOOTADD
        AND AH,0FCH
        CMP AH,80H
        JNE HPBOOTUNIT
        MOV AH,[BOOTPART]
HPBOOTADD:
        AND AH,3
        ADD AL,AH
HPBOOTUNIT:
        MOV [BOOTUNIT],AL
        ; Publish actual logical boot unit for SYS/FORMAT protection.
        PUSH ES
        MOV AX,HWSEG
        MOV ES,AX
        MOV AL,[BOOTUNIT]
        MOV BYTE PTR ES:[28H],AL
        POP ES
        XOR AX,AX
        MOV SS,AX
        MOV SP,3F00H
        CALL HPINIT
        CMP BYTE PTR [BOOTMEDIA],2
        JNE HPBOOTOK
        XOR BX,BX
        MOV BL,[BOOTUNIT]
        SUB BL,8
        SHL BX,1
        CMP BYTE PTR [HPABSENT+BX],0
        JE HPBOOTOK
HPBOOTSTOP:
        HLT
        JMP SHORT HPBOOTSTOP
HPBOOTOK:
IF JAPANESE
        CALL JP_INIT
ENDIF
        MOV AL,16H
        CALL DWORD PTR CS:[HWOUT]
        MOV AL,0BH
        CALL DWORD PTR CS:[HWOUT]
        CALL DWORD PTR CS:[RAMDETECT]
        MOV BX,AX
        MOV AX,SEG SYSINIT
        MOV DS,AX
        ASSUME DS:NOTHING
        MOV WORD PTR [CURRENT_DOS_LOCATION],0840H
        MOV WORD PTR [FINAL_DOS_LOCATION],0840H
        MOV WORD PTR [MEMORY_SIZE],BX
IF JAPANESE
        ; Reserve before SYSINIT relocates or builds the DOS arena.
        ; BX retains detected physical RAM for DOS BUFFERS defaults.
        MOV CS:[FEP_RAM_END],BX
        MOV DX,0040H             ; 1 KiB at 128 KiB
        CMP BX,4000H
        JB FEP_CACHE_READY
        MOV DX,0200H             ; 8 KiB at 256 KiB
        CMP BX,8000H
        JB FEP_CACHE_READY
        MOV DX,0400H             ; 16 KiB at 512 KiB
        CMP BX,0F000H
        JB FEP_CACHE_READY
        MOV DX,0800H             ; 32 KiB near 1 MiB (FF00h usable end)
FEP_CACHE_READY:
        MOV CS:[FEP_CACHE_PARAS],DX
        MOV AX,BX
        SUB AX,DX
        MOV CS:[FEP_CACHE_SEG],AX
        MOV WORD PTR [MEMORY_SIZE],AX
ENDIF
        ; Use DOS's own buffer pool (CONFIG.SYS BUFFERS overrides this).
        ; 128 KiB: 8 buffers; 256 KiB and above: 16 buffers.
        MOV AL,8
        CMP BX,4000H
        JB CACHEDEFAULT
        MOV AL,16
CACHEDEFAULT:
        MOV BYTE PTR [BUFFERS],AL
        MOV WORD PTR [DEVICE_LIST],OFFSET CONDEV
        MOV WORD PTR [DEVICE_LIST+2],0400H
        MOV AL,CS:[BOOTUNIT]
        INC AL
        MOV BYTE PTR [DEFAULT_DRIVE],AL
        JMP SYSINIT
CODE ENDS
END
