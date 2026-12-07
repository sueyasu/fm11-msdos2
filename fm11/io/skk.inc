; JP-5B read-only dictionary lookup. DS=resident CODE; no DOS reentry.
; Cache data is in FEP_CACHE_SEG, tags in this segment, 2..64 sectors.
; Unit-qualified sector tags; floppy entries invalidated on each open.
; HDD entries survive floppy opens; DOS writes invalidate their unit.
SKK_TAGS DW 64 DUP(0FFFFH)
SKK_NAME DB 'SKK     DIC'
SKK_UNIT DB 0FFH
SKK_CFG_UNIT DB 0FFH
SKK_CFG_NAME DB 11 DUP(20H)
SKK_LIST DB 0FFH,'SKK     DIC',36 DUP(0)
SKK_LIST_N DB 1
SKK_STAGE DB 48 DUP(0)
SKK_STAGE_N DB 0
SKK_CFG_LEFT DW 0
SKK_CFG_NEXT_SI DW 0
SKK_SLOT DB 0
SKK_TRIES DB 0
SKK_DIRECTION DB 0
SKK_KEYLEN DB 0
SKK_KEY DB 12 DUP(0)
SKK_COUNT DW 0
SKK_INDEX DW 0
SKK_MISS DB 0
SKK_VALUE_LEN DB 0
SKK_VALUE DB 24 DUP(0)
SKK_VIEW DB 48 DUP(0)
SKK_STREAM_BASE DW 0
SKK_STREAM_PAGES DW 0
SKK_START_PAGE DW 0
SKK_START_OFF DW 0
SKK_STOP_PAGE DW 0
SKK_STOP_OFF DW 0
SKK_PTR_PAGE DW 0
SKK_PTR_OFF DW 0
SKK_CUR_PAGE DW 0
SKK_CUR_OFF DW 0
SKK_ID DB 36 DUP(0)
SKK_DIRTY DB 0
SKK_FATS DW 0
SKK_ROOT DW 0
SKK_ROOT_END DW 0
SKK_DATA DW 0
SKK_SPC DW 0
SKK_MAXCLUS DW 0
SKK_FIRST DW 0
SKK_CLUSTER DW 0
SKK_CLUSTER_INDEX DW 0
SKK_RUN_FIRST DW 0
SKK_RUN_INDEX DW 0
SKK_RUN_LAST DW 0
SKK_BYTE_PAGE DW 0FFFFH
SKK_BYTE_OFF DW 0
SKK_FILE_PAGES DW 0
SKK_WANT DW 0
SKK_WITHIN DW 0
SKK_LO DW 0
SKK_HI DW 0
SKK_MID DW 0
SKK_BEST DW 0
SKK_END DW 0
SKK_REC DW 0
SKK_K DB 0
SKK_CMP DB 0

; ES:SI = normalized CONFIG value, CX = length. Explicit A:..I:
; and root 8.3 ASCII name; optional backslash. CF on invalid value.
PUBLIC FEP_SET_DICT
FEP_SET_DICT PROC FAR
        PUSH AX
        PUSH BX
        PUSH CX
        PUSH DX
        PUSH SI
        PUSH DI
        PUSH DS
        PUSH CS
        POP DS
        CLD
        MOV BYTE PTR [SKK_STAGE_N],0
        MOV [SKK_CFG_LEFT],CX
SKK_CFG_TOKEN:
        XOR BX,BX
        MOV CX,[SKK_CFG_LEFT]
        OR CX,CX
        JNZ SKK_MJ1
        JMP NEAR PTR SKK_CFG_REJECT
SKK_MJ1:
SKK_CFG_SPLIT:
        MOV AL,ES:[BX+SI]
        CMP AL,','
        JE SKK_CFG_SPLIT_END
        CMP AL,';'
        JE SKK_CFG_SPLIT_END
        INC BX
        LOOP SKK_CFG_SPLIT
SKK_CFG_SPLIT_END:
        MOV AX,SI
        ADD AX,BX
        MOV [SKK_CFG_NEXT_SI],AX
        SUB [SKK_CFG_LEFT],BX
        MOV CX,BX
        CALL SKK_PARSE_NAME
        JNC SKK_MJ2
        JMP NEAR PTR SKK_CFG_REJECT
SKK_MJ2:
        XOR AX,AX
        MOV AL,[SKK_STAGE_N]
        MOV BL,12
        MUL BL
        MOV DI,AX
        MOV [SKK_STAGE+DI],DL
        INC DI
        XOR BX,BX
SKK_STAGE_COPY:
        MOV AL,[SKK_CFG_NAME+BX]
        MOV [SKK_STAGE+DI],AL
        INC DI
        INC BX
        CMP BX,11
        JB SKK_STAGE_COPY
        INC BYTE PTR [SKK_STAGE_N]
        CMP WORD PTR [SKK_CFG_LEFT],0
        JE SKK_CFG_PUBLISH
        CMP BYTE PTR [SKK_STAGE_N],4
        JAE SKK_CFG_REJECT
        DEC WORD PTR [SKK_CFG_LEFT]
        MOV SI,[SKK_CFG_NEXT_SI]
        INC SI
        JMP SKK_CFG_TOKEN
SKK_CFG_PUBLISH:
        MOV AL,[SKK_STAGE_N]
        MOV [SKK_LIST_N],AL
        XOR BX,BX
SKK_LIST_COPY:
        MOV AL,[SKK_STAGE+BX]
        MOV [SKK_LIST+BX],AL
        INC BX
        CMP BX,48
        JB SKK_LIST_COPY
        CALL SKK_CACHE_RESET
        CLC
        JMP SHORT SKK_CFG_RETURN
SKK_CFG_REJECT:
        STC
SKK_CFG_RETURN:
        POP DS
        POP DI
        POP SI
        POP DX
        POP CX
        POP BX
        POP AX
        RET
FEP_SET_DICT ENDP

SKK_PARSE_NAME PROC NEAR
        CMP CX,3
        JAE SKK_CFG_MIN
        JMP SKK_CFG_BAD
SKK_CFG_MIN:
        MOV AL,ES:[SI]
        SUB AL,'A'
        CMP AL,8
        JBE SKK_CFG_DRIVE
        JMP SKK_CFG_BAD
SKK_CFG_DRIVE:
        MOV DL,AL
        CMP BYTE PTR ES:[SI+1],':'
        JE SKK_CFG_COLON
        JMP SKK_CFG_BAD
SKK_CFG_COLON:
        ADD SI,2
        SUB CX,2
        CMP BYTE PTR ES:[SI],5CH
        JNE SKK_CFG_CLEAR
        INC SI
        DEC CX
SKK_CFG_CLEAR:
        XOR BX,BX
SKK_CFG_FILL:
        MOV BYTE PTR [SKK_CFG_NAME+BX],20H
        INC BX
        CMP BX,11
        JB SKK_CFG_FILL
        XOR BX,BX
        XOR DH,DH
        OR CX,CX
        JNZ SKK_CFG_LOOP
        JMP SKK_CFG_BAD
SKK_CFG_LOOP:
        MOV AL,ES:[SI]
        INC SI
        CMP AL,'.'
        JNE SKK_CFG_CHAR
        OR DH,DH
        JZ SKK_MJ3
        JMP NEAR PTR SKK_CFG_BAD
SKK_MJ3:
        OR BX,BX
        JNZ SKK_MJ4
        JMP NEAR PTR SKK_CFG_BAD
SKK_MJ4:
        MOV DH,1
        MOV BX,8
        JMP SHORT SKK_CFG_NEXT
SKK_CFG_CHAR:
        CMP AL,'A'
        JB SKK_CFG_DIGIT
        CMP AL,'Z'
        JBE SKK_CFG_STORE
SKK_CFG_DIGIT:
        CMP AL,'0'
        JB SKK_CFG_OTHER
        CMP AL,'9'
        JBE SKK_CFG_STORE
SKK_CFG_OTHER:
        CMP AL,'_'
        JE SKK_CFG_STORE
        CMP AL,'-'
        JE SKK_MJ5
        JMP NEAR PTR SKK_CFG_BAD
SKK_MJ5:
SKK_CFG_STORE:
        OR DH,DH
        JNZ SKK_CFG_EXTENT
        CMP BX,8
        JAE SKK_CFG_BAD
        JMP SHORT SKK_CFG_WRITE
SKK_CFG_EXTENT:
        CMP BX,11
        JAE SKK_CFG_BAD
SKK_CFG_WRITE:
        MOV [SKK_CFG_NAME+BX],AL
        INC BX
SKK_CFG_NEXT:
        LOOP SKK_MJ6
        JMP SHORT SKK_MK6
SKK_MJ6:
        JMP NEAR PTR SKK_CFG_LOOP
SKK_MK6:
        CMP BX,8
        JNE SKK_CFG_COPY
        OR DH,DH
        JNZ SKK_CFG_BAD
SKK_CFG_COPY:
        CLC
        RET
SKK_CFG_BAD:
        STC
        RET
SKK_PARSE_NAME ENDP

SKK_SELECT_SLOT PROC NEAR
        MOV [SKK_SLOT],AL
        MOV BL,12
        MUL BL
        MOV SI,AX
        MOV AL,[SKK_LIST+SI]
        MOV [SKK_CFG_UNIT],AL
        INC SI
        XOR BX,BX
SKK_SELECT_COPY:
        MOV AL,[SKK_LIST+SI]
        MOV [SKK_NAME+BX],AL
        INC SI
        INC BX
        CMP BX,11
        JB SKK_SELECT_COPY
        RET
SKK_SELECT_SLOT ENDP

SKK_CACHE_RESET PROC NEAR
        MOV BYTE PTR [SKK_DIRTY],1
        MOV WORD PTR [SKK_BYTE_PAGE],0FFFFH
        PUSH AX
        PUSH CX
        PUSH DI
        PUSH ES
        PUSH DS
        POP ES
        MOV DI,OFFSET SKK_TAGS
        MOV AX,0FFFFH
        MOV CX,64
        CLD
        REP STOSW
        POP ES
        POP DI
        POP CX
        POP AX
        RET
SKK_CACHE_RESET ENDP

; DL=physical unit. Invalidate only that unit, preserving all registers.
; Mark current dictionary dirty even if no matching sector is cached.
SKK_CACHE_UNIT PROC NEAR
        PUSH AX
        PUSH BX
        PUSH CX
        PUSH DX
        CMP DL,[SKK_UNIT]
        JNE SKK_UNIT_TAG
        MOV BYTE PTR [SKK_DIRTY],1
        MOV WORD PTR [SKK_BYTE_PAGE],0FFFFH
SKK_UNIT_TAG:
        CMP DL,8
        JE SKK_UNIT_HDD
        XOR DH,DH
        MOV CL,11
        SHL DX,CL
        OR DX,8000H
        JMP SHORT SKK_UNIT_SCAN
SKK_UNIT_HDD:
        XOR DX,DX
SKK_UNIT_SCAN:
        XOR BX,BX
        MOV CX,64
SKK_UNIT_LOOP:
        MOV AX,[SKK_TAGS+BX]
        CMP AX,0FFFFH
        JE SKK_UNIT_NEXT
        TEST DX,8000H
        JNZ SKK_UNIT_FLOPPY
        TEST AX,8000H
        JZ SKK_UNIT_DROP
        JMP SHORT SKK_UNIT_NEXT
SKK_UNIT_FLOPPY:
        AND AX,0F800H
        CMP AX,DX
        JNE SKK_UNIT_NEXT
SKK_UNIT_DROP:
        MOV WORD PTR [SKK_TAGS+BX],0FFFFH
SKK_UNIT_NEXT:
        ADD BX,2
        LOOP SKK_UNIT_LOOP
        POP DX
        POP CX
        POP BX
        POP AX
        RET
SKK_CACHE_UNIT ENDP

; AX=logical dictionary-volume LBA. Return ES:DI cached sector, CF on error.
; Preserve all other registers. Never call DOS from this path.
SKK_SECTOR PROC NEAR
        PUSH AX
        PUSH BX
        PUSH CX
        PUSH DX
        PUSH SI
        MOV BX,[FEP_CACHE_PARAS]
        MOV CL,5
        SHR BX,CL
        DEC BX
        XOR DX,DX
        MOV DL,[SKK_UNIT]
        MOV SI,AX
        XOR SI,DX
        AND BX,SI
        MOV DI,BX
        MOV CL,9
        SHL DI,CL
        SHL BX,1
        MOV DX,[FEP_CACHE_SEG]
        MOV ES,DX
        MOV SI,AX
        CMP BYTE PTR [SKK_UNIT],8
        JE SKK_SECTOR_TAG
        XOR DX,DX
        MOV DL,[SKK_UNIT]
        MOV CL,11
        SHL DX,CL
        OR DX,8000H
        OR SI,DX
SKK_SECTOR_TAG:
        CMP SI,[SKK_TAGS+BX]
        JE SKK_SECTOR_OK
        MOV WORD PTR [SKK_TAGS+BX],0FFFFH
        SHL AX,1
        XOR DX,DX
        MOV DL,[SKK_UNIT]
        MOV CX,1
        CALL DWORD PTR CS:[HWREADRUN]
        JC SKK_SECTOR_DONE
        MOV [SKK_TAGS+BX],SI
SKK_SECTOR_OK:
        CLC
SKK_SECTOR_DONE:
        POP SI
        POP DX
        POP CX
        POP BX
        POP AX
        RET
SKK_SECTOR ENDP

; Check native BPB and find a regular root file named SKK.DIC.
; Root and FAT access use configured unit, not DOS's current drive.
SKK_OPEN PROC NEAR
        CLD
        MOV AL,[SKK_CFG_UNIT]
        CMP AL,0FFH
        JNE SKK_OPEN_UNIT
        MOV AL,[BOOTUNIT]
SKK_OPEN_UNIT:
        MOV [SKK_UNIT],AL
        MOV WORD PTR [SKK_BYTE_PAGE],0FFFFH
        CMP AL,8
        JE SKK_OPEN_HDD
        MOV DL,AL
        CALL SKK_CACHE_UNIT
SKK_OPEN_HDD:
        XOR AX,AX
        CALL SKK_SECTOR
        JNC SKK_J1
        JMP NEAR PTR SKK_OPEN_BAD
SKK_J1:
        XOR BX,BX
        MOV BL,[SKK_UNIT]
        SHL BX,1
        MOV SI,[BPBTAB+BX]
        PUSH SI
        ADD DI,11
        MOV CX,13
        REPE CMPSB
        POP SI
        JE SKK_J2
        JMP NEAR PTR SKK_OPEN_BAD
SKK_J2:
        XOR AX,AX
        MOV AL,[SI+2]
        MOV [SKK_SPC],AX
        MOV AX,[SI+11]
        MOV [SKK_FATS],AX
        SHL AX,1
        ADD AX,73
        MOV [SKK_ROOT],AX
        MOV DX,[SI+6]
        MOV CL,4
        SHR DX,CL
        ADD AX,DX
        MOV [SKK_ROOT_END],AX
        MOV [SKK_DATA],AX
        MOV BX,[SI+8]
        SUB BX,AX
        MOV AX,BX
        XOR DX,DX
        DIV WORD PTR [SKK_SPC]
        INC AX
        MOV [SKK_MAXCLUS],AX
        MOV AX,[SKK_ROOT]
SKK_ROOT_SECTOR:
        CMP AX,[SKK_ROOT_END]
        JB SKK_J3
        JMP NEAR PTR SKK_OPEN_BAD
SKK_J3:
        CALL SKK_SECTOR
        JNC SKK_J4
        JMP NEAR PTR SKK_OPEN_BAD
SKK_J4:
        MOV BX,16
SKK_ROOT_ENTRY:
        CMP BYTE PTR ES:[DI],0
        JNE SKK_J5
        JMP NEAR PTR SKK_OPEN_BAD
SKK_J5:
        CMP BYTE PTR ES:[DI],0E5H
        JE SKK_ROOT_NEXT
        TEST BYTE PTR ES:[DI+11],18H
        JNZ SKK_ROOT_NEXT
        PUSH DI
        MOV SI,OFFSET SKK_NAME
        MOV CX,11
        REPE CMPSB
        POP DI
        JE SKK_ROOT_FOUND
SKK_ROOT_NEXT:
        ADD DI,32
        DEC BX
        JZ SKK_J6
        JMP NEAR PTR SKK_ROOT_ENTRY
SKK_J6:
        INC AX
        JMP NEAR PTR SKK_ROOT_SECTOR
SKK_OPEN_BAD:
        STC
        RET
SKK_ROOT_FOUND:
        MOV AX,ES:[DI+26]
        CMP AX,2
        JAE SKK_ERR_J1
        JMP NEAR PTR SKK_OPEN_BAD
SKK_ERR_J1:
        CMP AX,[SKK_MAXCLUS]
        JBE SKK_ERR_J2
        JMP NEAR PTR SKK_OPEN_BAD
SKK_ERR_J2:
        MOV [SKK_FIRST],AX
        MOV [SKK_CLUSTER],AX
        MOV [SKK_RUN_FIRST],AX
        MOV WORD PTR [SKK_RUN_INDEX],0
        MOV WORD PTR [SKK_RUN_LAST],0
        MOV WORD PTR [SKK_CLUSTER_INDEX],0
        MOV AX,ES:[DI+28]
        MOV DX,ES:[DI+30]
        MOV BX,512
        CMP DX,BX
        JB SKK_ERR_J3
        JMP NEAR PTR SKK_OPEN_BAD
SKK_ERR_J3:
        DIV BX
        OR DX,DX
        JZ SKK_J7
        JMP NEAR PTR SKK_OPEN_BAD
SKK_J7:
        CMP AX,2
        JAE SKK_J8
        JMP NEAR PTR SKK_OPEN_BAD
SKK_J8:
        MOV BX,[SKK_MAXCLUS]
        DEC BX
        PUSH AX
        MOV AX,BX
        MUL WORD PTR [SKK_SPC]
        MOV BX,AX
        POP AX
        CMP AX,BX
        JBE SKK_J9
        JMP NEAR PTR SKK_OPEN_BAD
SKK_J9:
        MOV [SKK_FILE_PAGES],AX
        XOR AX,AX
        CALL SKK_FILE_PAGE
        JNC SKK_J10
        JMP NEAR PTR SKK_OPEN_BAD
SKK_J10:
        CMP WORD PTR ES:[DI],4D46H
        JE SKK_J11
        JMP NEAR PTR SKK_OPEN_BAD
SKK_J11:
        CMP WORD PTR ES:[DI+2],3131H
        JE SKK_J12
        JMP NEAR PTR SKK_OPEN_BAD
SKK_J12:
        CMP WORD PTR ES:[DI+4],4B53H
        JE SKK_J13
        JMP NEAR PTR SKK_OPEN_BAD
SKK_J13:
        CMP WORD PTR ES:[DI+6],324BH
        JE SKK_J14
        JMP NEAR PTR SKK_OPEN_BAD
SKK_J14:
        MOV AX,[SKK_FILE_PAGES]
        CMP AX,ES:[DI+10]
        JE SKK_J15
        JMP NEAR PTR SKK_OPEN_BAD
SKK_J15:
        CMP AX,7FFFH
        JBE SKK_HDR_SIZE
        JMP NEAR PTR SKK_OPEN_BAD
SKK_HDR_SIZE:
        MOV AX,ES:[DI+8]
        OR AX,AX
        JNZ SKK_HDR_NONZERO
        JMP NEAR PTR SKK_OPEN_BAD
SKK_HDR_NONZERO:
        MOV BX,AX
        INC BX
        CMP BX,[SKK_FILE_PAGES]
        JB SKK_HDR_LEAVES
        JMP NEAR PTR SKK_OPEN_BAD
SKK_HDR_LEAVES:
        MOV [SKK_STREAM_BASE],BX
        MOV DX,[SKK_FILE_PAGES]
        SUB DX,BX
        MOV [SKK_STREAM_PAGES],DX
        CLC
        RET
SKK_OPEN ENDP

; AX=current cluster -> AX=next cluster, CF invalid or end of chain.
; FAT12 words may straddle two sectors.
SKK_FAT_NEXT PROC NEAR
        PUSH BX
        PUSH CX
        PUSH DX
        PUSH SI
        MOV SI,AX
        MOV BX,AX
        SHR BX,1
        ADD BX,AX
        MOV AX,BX
        MOV CL,9
        SHR AX,CL
        CMP AX,[SKK_FATS]
        JB SKK_J16
        JMP NEAR PTR SKK_FAT_BAD
SKK_J16:
        ADD AX,73
        AND BX,511
        CALL SKK_SECTOR
        JNC SKK_J17
        JMP NEAR PTR SKK_FAT_DONE
SKK_J17:
        CMP BX,511
        JE SKK_FAT_CROSS
        MOV AX,ES:[BX+DI]
        JMP NEAR PTR SKK_FAT_DECODE
SKK_FAT_CROSS:
        MOV DL,ES:[BX+DI]
        INC AX
        MOV BX,[SKK_FATS]
        ADD BX,73
        CMP AX,BX
        JB SKK_J18
        JMP NEAR PTR SKK_FAT_BAD
SKK_J18:
        CALL SKK_SECTOR
        JNC SKK_J19
        JMP NEAR PTR SKK_FAT_DONE
SKK_J19:
        MOV DH,ES:[DI]
        MOV AX,DX
SKK_FAT_DECODE:
        TEST SI,1
        JZ SKK_FAT_EVEN
        MOV CL,4
        SHR AX,CL
SKK_FAT_EVEN:
        AND AX,0FFFH
        CMP AX,SI
        JE SKK_FAT_BAD
        CMP AX,2
        JB SKK_FAT_BAD
        CMP AX,[SKK_MAXCLUS]
        JA SKK_FAT_BAD
        CLC
        JMP NEAR PTR SKK_FAT_DONE
SKK_FAT_BAD:
        STC
SKK_FAT_DONE:
        POP SI
        POP DX
        POP CX
        POP BX
        RET
SKK_FAT_NEXT ENDP

; AX=file page number -> ES:DI cached page. Follow FAT even if fragmented.
; Reuse the last cluster cursor on forward seeks.
SKK_FILE_PAGE PROC NEAR
        CMP AX,[SKK_FILE_PAGES]
        JB SKK_J20
        JMP NEAR PTR SKK_PAGE_BAD
SKK_J20:
        XOR DX,DX
        DIV WORD PTR [SKK_SPC]
        MOV [SKK_WANT],AX
        MOV [SKK_WITHIN],DX
        CMP AX,[SKK_RUN_INDEX]
        JB SKK_PAGE_CURSOR
        CMP AX,[SKK_RUN_LAST]
        JA SKK_PAGE_CURSOR
        MOV [SKK_CLUSTER_INDEX],AX
        SUB AX,[SKK_RUN_INDEX]
        ADD AX,[SKK_RUN_FIRST]
        MOV [SKK_CLUSTER],AX
        JMP NEAR PTR SKK_PAGE_MAP
SKK_PAGE_CURSOR:
        CMP AX,[SKK_RUN_LAST]
        JBE SKK_PAGE_CURSOR_TEST
        MOV DX,[SKK_RUN_LAST]
        CMP DX,[SKK_CLUSTER_INDEX]
        JBE SKK_PAGE_CURSOR_TEST
        MOV [SKK_CLUSTER_INDEX],DX
        SUB DX,[SKK_RUN_INDEX]
        ADD DX,[SKK_RUN_FIRST]
        MOV [SKK_CLUSTER],DX
SKK_PAGE_CURSOR_TEST:
        CMP AX,[SKK_CLUSTER_INDEX]
        JAE SKK_PAGE_SEEK
        MOV AX,[SKK_FIRST]
        MOV [SKK_CLUSTER],AX
        MOV [SKK_RUN_FIRST],AX
        MOV WORD PTR [SKK_RUN_INDEX],0
        MOV WORD PTR [SKK_RUN_LAST],0
        MOV WORD PTR [SKK_CLUSTER_INDEX],0
SKK_PAGE_SEEK:
        MOV AX,[SKK_CLUSTER_INDEX]
        CMP AX,[SKK_WANT]
        JNE JP6J2
        JMP NEAR PTR SKK_PAGE_MAP
JP6J2:
        MOV AX,[SKK_CLUSTER]
        CALL SKK_FAT_NEXT
        JNC JP6J1
        JMP NEAR PTR SKK_PAGE_BAD
JP6J1:
        MOV DX,[SKK_CLUSTER]
        INC DX
        MOV [SKK_CLUSTER],AX
        INC WORD PTR [SKK_CLUSTER_INDEX]
        CMP AX,DX
        JE SKK_PAGE_EXTEND
        MOV [SKK_RUN_FIRST],AX
        MOV AX,[SKK_CLUSTER_INDEX]
        MOV [SKK_RUN_INDEX],AX
SKK_PAGE_EXTEND:
        MOV AX,[SKK_CLUSTER_INDEX]
        MOV [SKK_RUN_LAST],AX
        JMP NEAR PTR SKK_PAGE_SEEK
SKK_PAGE_MAP:
        MOV AX,[SKK_CLUSTER]
        SUB AX,2
        MUL WORD PTR [SKK_SPC]
        ADD AX,[SKK_DATA]
        ADD AX,[SKK_WITHIN]
        CALL SKK_SECTOR
        RET
SKK_PAGE_BAD:
        STC
        RET
SKK_FILE_PAGE ENDP

; Convert complete kana composition into 1..83 hiragana indices.
; Katakana normalizes to the same reading. No mixed ASCII/punctuation.
SKK_READING PROC NEAR
        XOR CX,CX
        MOV CL,[FEP_COMP_LEN]
        CMP BYTE PTR [FEP_OKURI_KEY],0
        JE SKK_READ_NONOKURI
        MOV CL,[FEP_OKURI_POS]
        CMP CL,[FEP_COMP_LEN]
        JB JP5OKJ4
        JMP NEAR PTR SKK_READ_BAD
JP5OKJ4:
        CMP CL,22
        JBE JP5OKJ5
        JMP NEAR PTR SKK_READ_BAD
JP5OKJ5:
SKK_READ_NONOKURI:
        OR CX,CX
        JNZ SKK_READ_NONEMPTY
        JMP NEAR PTR SKK_READ_BAD
SKK_READ_NONEMPTY:
        TEST CL,1
        JZ SKK_J21
        JMP NEAR PTR SKK_READ_BAD
SKK_J21:
        SHR CL,1
        MOV [SKK_KEYLEN],CL
        XOR BX,BX
        XOR SI,SI
SKK_READ_LOOP:
        MOV AX,[FEP_COMP+SI]
        CMP AL,82H
        JE SKK_READ_HIRA
        CMP AL,83H
        JE SKK_J22
        JMP NEAR PTR SKK_READ_BAD
SKK_J22:
        MOV AL,AH
        CMP AL,7FH
        JNE SKK_J23
        JMP NEAR PTR SKK_READ_BAD
SKK_J23:
        JB SKK_READ_KATA
        DEC AL
SKK_READ_KATA:
        SUB AL,3FH
        JMP NEAR PTR SKK_READ_CHECK
SKK_READ_HIRA:
        MOV AL,AH
        SUB AL,9EH
SKK_READ_CHECK:
        CMP AL,1
        JB SKK_READ_BAD
        CMP AL,83
        JA SKK_READ_BAD
        MOV [SKK_KEY+BX],AL
        INC BX
        ADD SI,2
        DEC CX
        JZ SKK_READ_DONE
        JMP NEAR PTR SKK_READ_LOOP
SKK_READ_DONE:
        MOV AL,[FEP_OKURI_KEY]
        OR AL,AL
        JZ SKK_READ_SUCCESS
        MOV [SKK_KEY+BX],AL
        INC BYTE PTR [SKK_KEYLEN]
SKK_READ_SUCCESS:
        CLC
        RET
SKK_READ_BAD:
        STC
        RET
SKK_READING ENDP

; AX=leaf page, check used extent, DI=first record.
SKK_LEAF PROC NEAR
        CALL SKK_FILE_PAGE
        JC SKK_LEAF_BAD
        MOV AX,ES:[DI]
        CMP AX,2
        JBE SKK_LEAF_BAD
        CMP AX,512
        JA SKK_LEAF_BAD
        ADD AX,DI
        MOV [SKK_END],AX
        ADD DI,2
        CLC
        RET
SKK_LEAF_BAD:
        STC
        RET
SKK_LEAF ENDP

; Leaf record: key length, count (word), start/end page+offset,
; then reading bytes. Save record offset for a matching entry.
SKK_COMPARE PROC NEAR
        MOV AX,DI
        ADD AX,11
        CMP AX,[SKK_END]
        JBE SKK_C1_J1
        JMP NEAR PTR SKK_COMPARE_BAD
SKK_C1_J1:
        MOV [SKK_REC],DI
        XOR AX,AX
        MOV AL,ES:[DI]
        CMP AL,1
        JAE SKK_C1_J2
        JMP NEAR PTR SKK_COMPARE_BAD
SKK_C1_J2:
        CMP AL,12
        JBE SKK_C1_J3
        JMP NEAR PTR SKK_COMPARE_BAD
SKK_C1_J3:
        CMP WORD PTR ES:[DI+1],0
        JNE SKK_C1_J4
        JMP NEAR PTR SKK_COMPARE_BAD
SKK_C1_J4:
        MOV [SKK_K],AL
        ADD DI,11
        MOV DX,DI
        ADD DX,AX
        CMP DX,[SKK_END]
        JBE SKK_C1_J5
        JMP NEAR PTR SKK_COMPARE_BAD
SKK_C1_J5:
        XOR BX,BX
        XOR CX,CX
        MOV CL,[SKK_KEYLEN]
        CMP CL,[SKK_K]
        JBE SKK_COMPARE_LOOP
        MOV CL,[SKK_K]
SKK_COMPARE_LOOP:
        MOV AL,[SKK_KEY+BX]
        CMP AL,ES:[DI]
        JB SKK_COMPARE_LESS
        JA SKK_COMPARE_MORE
        INC BX
        INC DI
        LOOP SKK_COMPARE_LOOP
        MOV AL,[SKK_KEYLEN]
        CMP AL,[SKK_K]
        JB SKK_COMPARE_LESS
        JA SKK_COMPARE_MORE
        XOR AL,AL
        JMP NEAR PTR SKK_COMPARE_DONE
SKK_COMPARE_LESS:
        MOV AL,0FFH
        JMP NEAR PTR SKK_COMPARE_DONE
SKK_COMPARE_MORE:
        MOV AL,1
SKK_COMPARE_DONE:
        MOV [SKK_CMP],AL
        MOV DI,DX
        CLC
        RET
SKK_COMPARE_BAD:
        STC
        RET
SKK_COMPARE ENDP

; Load matched record's candidate extent. Offsets are relative to
; the stream, not physical disk sectors; FAT mapping remains unchanged.
SKK_EXTENT PROC NEAR
        MOV DI,[SKK_REC]
        MOV AX,ES:[DI+3]
        CMP AX,[SKK_STREAM_PAGES]
        JB SKK_C1_J6
        JMP NEAR PTR SKK_EXTENT_BAD
SKK_C1_J6:
        MOV [SKK_START_PAGE],AX
        MOV AX,ES:[DI+5]
        CMP AX,512
        JB SKK_C1_J7
        JMP NEAR PTR SKK_EXTENT_BAD
SKK_C1_J7:
        MOV [SKK_START_OFF],AX
        MOV AX,ES:[DI+7]
        CMP AX,[SKK_STREAM_PAGES]
        JBE SKK_C1_J8
        JMP NEAR PTR SKK_EXTENT_BAD
SKK_C1_J8:
        MOV [SKK_STOP_PAGE],AX
        MOV BX,ES:[DI+9]
        CMP BX,512
        JB SKK_C1_J9
        JMP NEAR PTR SKK_EXTENT_BAD
SKK_C1_J9:
        CMP AX,[SKK_STREAM_PAGES]
        JNE SKK_EXTENT_ORDER
        OR BX,BX
        JNZ SKK_EXTENT_BAD
SKK_EXTENT_ORDER:
        CMP AX,[SKK_START_PAGE]
        JB SKK_EXTENT_BAD
        JA SKK_EXTENT_OK
        CMP BX,[SKK_START_OFF]
        JBE SKK_EXTENT_BAD
SKK_EXTENT_OK:
        MOV [SKK_STOP_OFF],BX
        MOV AX,ES:[DI+1]
        MOV [SKK_COUNT],AX
        CALL SKK_PTR_START
        CLC
        RET
SKK_EXTENT_BAD:
        STC
        RET
SKK_EXTENT ENDP

SKK_PTR_START PROC NEAR
        MOV AX,[SKK_START_PAGE]
        MOV [SKK_PTR_PAGE],AX
        MOV AX,[SKK_START_OFF]
        MOV [SKK_PTR_OFF],AX
        RET
SKK_PTR_START ENDP

; CF=1 if pointer is at or beyond the exclusive stop.
SKK_PTR_LIMIT PROC NEAR
        MOV AX,[SKK_PTR_PAGE]
        CMP AX,[SKK_STOP_PAGE]
        JB SKK_PTR_BEFORE
        JA SKK_PTR_AFTER
        MOV AX,[SKK_PTR_OFF]
        CMP AX,[SKK_STOP_OFF]
        JB SKK_PTR_BEFORE
SKK_PTR_AFTER:
        STC
        RET
SKK_PTR_BEFORE:
        CLC
        RET
SKK_PTR_LIMIT ENDP

; Get one stream byte, advance pointer. Preserve all but AX/flags.
; File pages may cross clusters; SKK_FILE_PAGE uses the existing cache.
SKK_BYTE PROC NEAR
        PUSH BX
        PUSH CX
        PUSH DX
        PUSH SI
        PUSH DI
        PUSH ES
        CALL SKK_PTR_LIMIT
        JNC JP6J3
        JMP NEAR PTR SKK_BYTE_DONE
JP6J3:
        MOV AX,[SKK_PTR_PAGE]
        CMP AX,[SKK_BYTE_PAGE]
        JNE SKK_BYTE_MAP
        MOV ES,[FEP_CACHE_SEG]
        MOV DI,[SKK_BYTE_OFF]
        JMP SHORT SKK_BYTE_READ
SKK_BYTE_MAP:
        ADD AX,[SKK_STREAM_BASE]
        CALL SKK_FILE_PAGE
        JC SKK_BYTE_DONE
        MOV AX,[SKK_PTR_PAGE]
        MOV [SKK_BYTE_PAGE],AX
        MOV [SKK_BYTE_OFF],DI
SKK_BYTE_READ:
        ADD DI,[SKK_PTR_OFF]
        MOV AL,ES:[DI]
        INC WORD PTR [SKK_PTR_OFF]
        CMP WORD PTR [SKK_PTR_OFF],512
        JB SKK_BYTE_OK
        MOV WORD PTR [SKK_PTR_OFF],0
        INC WORD PTR [SKK_PTR_PAGE]
SKK_BYTE_OK:
        CLC
SKK_BYTE_DONE:
        POP ES
        POP DI
        POP SI
        POP DX
        POP CX
        POP BX
        RET
SKK_BYTE ENDP

; Subtract AX (1..26) bytes from pointer, check lower bound.
SKK_PTR_SUB PROC NEAR
        CMP [SKK_PTR_OFF],AX
        JAE SKK_SUB_OFFSET
        CMP WORD PTR [SKK_PTR_PAGE],0
        JE SKK_SUB_BAD
        DEC WORD PTR [SKK_PTR_PAGE]
        ADD WORD PTR [SKK_PTR_OFF],512
SKK_SUB_OFFSET:
        SUB [SKK_PTR_OFF],AX
        MOV AX,[SKK_PTR_PAGE]
        CMP AX,[SKK_START_PAGE]
        JB SKK_SUB_BAD
        JA SKK_SUB_OK
        MOV AX,[SKK_PTR_OFF]
        CMP AX,[SKK_START_OFF]
        JB SKK_SUB_BAD
SKK_SUB_OK:
        CLC
        RET
SKK_SUB_BAD:
        STC
        RET
SKK_PTR_SUB ENDP

; Validate candidate size (even 2..24).
SKK_SIZE PROC NEAR
        CMP AL,2
        JB SKK_SIZE_BAD
        CMP AL,24
        JA SKK_SIZE_BAD
        TEST AL,1
        JNZ SKK_SIZE_BAD
        CLC
        RET
SKK_SIZE_BAD:
        STC
        RET
SKK_SIZE ENDP

; Load one candidate at pointer and advance to its successor.
; Validate fullwidth Shift-JIS, footer and list end before publication.
SKK_LOAD PROC NEAR
        MOV WORD PTR [SKK_BYTE_PAGE],0FFFFH
        MOV AX,[SKK_PTR_PAGE]
        MOV [SKK_CUR_PAGE],AX
        MOV AX,[SKK_PTR_OFF]
        MOV [SKK_CUR_OFF],AX
        CALL SKK_BYTE
        JNC SKK_C1_J10
        JMP NEAR PTR SKK_LOAD_BAD
SKK_C1_J10:
        CALL SKK_SIZE
        JNC SKK_C1_J11
        JMP NEAR PTR SKK_LOAD_BAD
SKK_C1_J11:
        MOV [SKK_VALUE_LEN],AL
        XOR CX,CX
        MOV CL,AL
        XOR BX,BX
SKK_LOAD_PAIR:
        CALL SKK_BYTE
        JNC SKK_C1_J12
        JMP NEAR PTR SKK_LOAD_BAD
SKK_C1_J12:
        MOV [SKK_VALUE+BX],AL
        CALL SKK_BYTE
        JNC SKK_C1_J13
        JMP NEAR PTR SKK_LOAD_BAD
SKK_C1_J13:
        MOV AH,AL
        MOV AL,[SKK_VALUE+BX]
        CMP AL,81H
        JAE SKK_C1_J14
        JMP NEAR PTR SKK_LOAD_BAD
SKK_C1_J14:
        CMP AL,9FH
        JBE SKK_LOAD_TRAIL
        CMP AL,0E0H
        JAE SKK_C1_J15
        JMP NEAR PTR SKK_LOAD_BAD
SKK_C1_J15:
        CMP AL,0EAH
        JBE SKK_C1_J16
        JMP NEAR PTR SKK_LOAD_BAD
SKK_C1_J16:
        JNE SKK_LOAD_TRAIL
        CMP AH,9FH
        JB SKK_C1_J17
        JMP NEAR PTR SKK_LOAD_BAD
SKK_C1_J17:
SKK_LOAD_TRAIL:
        CMP AH,40H
        JAE SKK_C1_J18
        JMP NEAR PTR SKK_LOAD_BAD
SKK_C1_J18:
        CMP AH,0FCH
        JBE SKK_C1_J19
        JMP NEAR PTR SKK_LOAD_BAD
SKK_C1_J19:
        CMP AH,7FH
        JNE SKK_C1_J20
        JMP NEAR PTR SKK_LOAD_BAD
SKK_C1_J20:
        MOV [SKK_VALUE+BX+1],AH
        ADD BX,2
        SUB CX,2
        JZ SKK_C1_J21
        JMP NEAR PTR SKK_LOAD_PAIR
SKK_C1_J21:
        CALL SKK_BYTE
        JNC SKK_C1_J22
        JMP NEAR PTR SKK_LOAD_BAD
SKK_C1_J22:
        CMP AL,[SKK_VALUE_LEN]
        JE SKK_C1_J23
        JMP NEAR PTR SKK_LOAD_BAD
SKK_C1_J23:
        MOV AX,[SKK_INDEX]
        INC AX
        CMP AX,[SKK_COUNT]
        JE SKK_LOAD_LAST
        CALL SKK_PTR_LIMIT
        JC SKK_LOAD_BAD
        CLC
        RET
SKK_LOAD_LAST:
        MOV AX,[SKK_PTR_PAGE]
        CMP AX,[SKK_STOP_PAGE]
        JNE SKK_LOAD_BAD
        MOV AX,[SKK_PTR_OFF]
        CMP AX,[SKK_STOP_OFF]
        JNE SKK_LOAD_BAD
        CLC
        RET
SKK_LOAD_BAD:
        STC
        RET
SKK_LOAD ENDP

; On floppy, reopen and compare header on each navigation. On HDD,
; reopen after a DOS write invalidates the cache. Same dictionary may
; have moved to a different FAT chain. Keep current candidate on RAM only.
SKK_REOPEN PROC NEAR
        CMP BYTE PTR [SKK_UNIT],8
        JNE SKK_REOPEN_READ
        CMP BYTE PTR [SKK_DIRTY],0
        JNE SKK_REOPEN_READ
        CLC
        RET
SKK_REOPEN_READ:
        CALL SKK_OPEN
        JC SKK_REOPEN_BAD
        ADD DI,8
        MOV SI,OFFSET SKK_ID
        MOV CX,36
        CLD
        REPE CMPSB
        JNE SKK_REOPEN_BAD
        MOV BYTE PTR [SKK_DIRTY],0
        CLC
        RET
SKK_REOPEN_BAD:
        STC
        RET
SKK_REOPEN ENDP

; AL=0 next, nonzero previous. Only the current candidate is resident.
SKK_MOVE_ONE PROC NEAR
        PUSH ES
        PUSH AX
        CALL SKK_REOPEN
        POP AX
        JNC SKK_C1_J24
        JMP NEAR PTR SKK_MOVE_BAD
SKK_C1_J24:
SKK_MOVE_READY:
        OR AL,AL
        JNZ SKK_MOVE_PREV
        INC WORD PTR [SKK_INDEX]
        MOV AX,[SKK_INDEX]
        CMP AX,[SKK_COUNT]
        JAE SKK_C1_J25
        JMP NEAR PTR SKK_MOVE_LOAD
SKK_C1_J25:
        MOV WORD PTR [SKK_INDEX],0
        CALL SKK_PTR_START
        JMP NEAR PTR SKK_MOVE_LOAD
SKK_MOVE_PREV:
        CMP WORD PTR [SKK_INDEX],0
        JNE SKK_MOVE_BACK
        MOV AX,[SKK_COUNT]
        DEC AX
        MOV [SKK_INDEX],AX
        MOV AX,[SKK_STOP_PAGE]
        MOV [SKK_PTR_PAGE],AX
        MOV AX,[SKK_STOP_OFF]
        MOV [SKK_PTR_OFF],AX
        JMP NEAR PTR SKK_MOVE_FOOTER
SKK_MOVE_BACK:
        DEC WORD PTR [SKK_INDEX]
        MOV AX,[SKK_CUR_PAGE]
        MOV [SKK_PTR_PAGE],AX
        MOV AX,[SKK_CUR_OFF]
        MOV [SKK_PTR_OFF],AX
SKK_MOVE_FOOTER:
        MOV WORD PTR [SKK_BYTE_PAGE],0FFFFH
        MOV AX,1
        CALL SKK_PTR_SUB
        JC SKK_MOVE_BAD
        CALL SKK_BYTE
        JC SKK_MOVE_BAD
        CALL SKK_SIZE
        JC SKK_MOVE_BAD
        XOR AH,AH
        ADD AX,2
        CALL SKK_PTR_SUB
        JC SKK_MOVE_BAD
SKK_MOVE_LOAD:
        CALL SKK_LOAD
        JNC SKK_MOVE_DONE
SKK_MOVE_BAD:
        CALL SKK_CANCEL
        MOV BYTE PTR [SKK_MISS],1
SKK_MOVE_DONE:
        POP ES
        RET
SKK_MOVE_ONE ENDP

; Binary search first reading of each leaf, then scan that leaf.
; ES must be restored for the caller's original DOS request.
SKK_LOOKUP_ONE PROC NEAR
        PUSH ES
        MOV WORD PTR [SKK_COUNT],0
        MOV WORD PTR [SKK_INDEX],0
        MOV BYTE PTR [SKK_MISS],1
        CALL SKK_READING
        JNC SKK_J44
        JMP NEAR PTR SKK_LOOKUP_DONE
SKK_J44:
        CALL SKK_OPEN
        JNC SKK_J45
        JMP NEAR PTR SKK_LOOKUP_DONE
SKK_J45:
        MOV [SKK_HI],AX
        ADD DI,8
        XOR BX,BX
        MOV CX,36
SKK_SAVE_ID:
        MOV AL,ES:[DI]
        MOV [SKK_ID+BX],AL
        INC DI
        INC BX
        LOOP SKK_SAVE_ID
        MOV BYTE PTR [SKK_DIRTY],0
        MOV WORD PTR [SKK_LO],1
        MOV WORD PTR [SKK_BEST],0
SKK_SEARCH:
        MOV AX,[SKK_LO]
        CMP AX,[SKK_HI]
        JBE SKK_J46
        JMP NEAR PTR SKK_SEARCH_LEAF
SKK_J46:
        ADD AX,[SKK_HI]
        SHR AX,1
        MOV [SKK_MID],AX
        CALL SKK_LEAF
        JNC SKK_J47
        JMP NEAR PTR SKK_LOOKUP_DONE
SKK_J47:
        CALL SKK_COMPARE
        JNC SKK_J48
        JMP NEAR PTR SKK_LOOKUP_DONE
SKK_J48:
        MOV AX,[SKK_MID]
        CMP BYTE PTR [SKK_CMP],0FFH
        JE SKK_SEARCH_LEFT
        MOV [SKK_BEST],AX
        INC AX
        MOV [SKK_LO],AX
        JMP NEAR PTR SKK_SEARCH
SKK_SEARCH_LEFT:
        DEC AX
        MOV [SKK_HI],AX
        JMP NEAR PTR SKK_SEARCH
SKK_SEARCH_LEAF:
        MOV AX,[SKK_BEST]
        OR AX,AX
        JNZ SKK_J49
        JMP NEAR PTR SKK_LOOKUP_DONE
SKK_J49:
        CALL SKK_LEAF
        JNC SKK_J50
        JMP NEAR PTR SKK_LOOKUP_DONE
SKK_J50:
SKK_SCAN:
        CMP DI,[SKK_END]
        JB SKK_ERR_J4
        JMP NEAR PTR SKK_LOOKUP_DONE
SKK_ERR_J4:
        CALL SKK_COMPARE
        JNC SKK_ERR_J5
        JMP NEAR PTR SKK_LOOKUP_DONE
SKK_ERR_J5:
        CMP BYTE PTR [SKK_CMP],0FFH
        JNE SKK_ERR_J6
        JMP NEAR PTR SKK_LOOKUP_DONE
SKK_ERR_J6:
        CMP BYTE PTR [SKK_CMP],0
        JNE SKK_SCAN
        CALL SKK_EXTENT
        JC SKK_LOOKUP_FAIL
        CALL SKK_LOAD
        JC SKK_LOOKUP_FAIL
        MOV BYTE PTR [SKK_MISS],0
        JMP NEAR PTR SKK_LOOKUP_DONE
SKK_LOOKUP_FAIL:
        CALL SKK_CANCEL
        MOV BYTE PTR [SKK_MISS],1
SKK_LOOKUP_DONE:
        POP ES
        RET
SKK_LOOKUP_ONE ENDP

; Open only as many dictionaries as needed to find the first match.
; Counts and indices are local to the active dictionary.
SKK_LOOKUP PROC NEAR
        MOV BYTE PTR [SKK_DIRECTION],0
        MOV AL,0
        MOV AH,[SKK_LIST_N]
        MOV [SKK_TRIES],AH
        JMP SHORT SKK_TRY_SLOT
; Within a dictionary retain the original streaming cursor. Only at
; either boundary search the next/previous configured root file.
SKK_MOVE LABEL NEAR
        CMP BYTE PTR [SKK_LIST_N],1
        JNE SKK_MOVE_MULTIPLE
SKK_MOVE_LOCAL:
        JMP SKK_MOVE_ONE
SKK_MOVE_MULTIPLE:
        MOV [SKK_DIRECTION],AL
        OR AL,AL
        JNZ SKK_MOVE_TEST_PREV
        MOV AX,[SKK_INDEX]
        INC AX
        CMP AX,[SKK_COUNT]
        JAE SKK_MOVE_BOUNDARY
        XOR AL,AL
        JMP SHORT SKK_MOVE_LOCAL
SKK_MOVE_TEST_PREV:
        CMP WORD PTR [SKK_INDEX],0
        JNE SKK_MOVE_LOCAL
SKK_MOVE_BOUNDARY:
        MOV AL,[SKK_LIST_N]
        MOV [SKK_TRIES],AL
        MOV AL,[SKK_SLOT]
        JMP SHORT SKK_STEP_SLOT
; AL = slot. Each boundary search visits each slot at most once,
; including the original slot for wrap when no other dictionary matches.
SKK_TRY_SLOT:
        CALL SKK_SELECT_SLOT
        CALL SKK_LOOKUP_ONE
        CMP WORD PTR [SKK_COUNT],0
        JNE SKK_TRY_FOUND
        DEC BYTE PTR [SKK_TRIES]
        JZ SKK_TRY_DONE
        MOV AL,[SKK_SLOT]
SKK_STEP_SLOT:
        CMP BYTE PTR [SKK_DIRECTION],0
        JNE SKK_STEP_PREV
        INC AL
        CMP AL,[SKK_LIST_N]
        JB SKK_TRY_SLOT
        XOR AL,AL
        JMP SHORT SKK_TRY_SLOT
SKK_STEP_PREV:
        OR AL,AL
        JNZ SKK_STEP_DEC
        MOV AL,[SKK_LIST_N]
SKK_STEP_DEC:
        DEC AL
        JMP SHORT SKK_TRY_SLOT
SKK_TRY_FOUND:
        CMP BYTE PTR [SKK_DIRECTION],0
        JE SKK_TRY_DONE
        CMP WORD PTR [SKK_COUNT],1
        JE SKK_TRY_DONE
        ; First candidate already loaded. Existing reverse wrap
        ; reads the last candidate directly via its length footer.
        PUSH ES
        MOV AL,1
        JMP SKK_MOVE_READY
SKK_TRY_DONE:
        RET
SKK_LOOKUP ENDP

; SI=candidate bytes, CX=length. Caller guarantees SKK_COUNT nonzero.
SKK_SELECTED PROC NEAR
        MOV SI,OFFSET SKK_VALUE
        XOR CX,CX
        MOV CL,[SKK_VALUE_LEN]
        CMP BYTE PTR [FEP_OKURI_KEY],0
        JE SKK_SELECTED_DONE
        PUSH AX
        PUSH BX
        PUSH DI
        XOR BX,BX
        MOV DI,CX
SKK_VIEW_STEM:
        MOV AL,[SKK_VALUE+BX]
        MOV [SKK_VIEW+BX],AL
        INC BX
        CMP BX,DI
        JB SKK_VIEW_STEM
        XOR SI,SI
        XOR AX,AX
        MOV AL,[FEP_OKURI_POS]
        MOV SI,AX
        XOR CX,CX
        MOV CL,[FEP_COMP_LEN]
SKK_VIEW_SUFFIX:
        CMP SI,CX
        JAE SKK_VIEW_DONE
        MOV AL,[FEP_COMP+SI]
        MOV [SKK_VIEW+BX],AL
        INC SI
        INC BX
        JMP SHORT SKK_VIEW_SUFFIX
SKK_VIEW_DONE:
        MOV CX,BX
        MOV SI,OFFSET SKK_VIEW
        POP DI
        POP BX
        POP AX
SKK_SELECTED_DONE:
        RET
SKK_SELECTED ENDP

SKK_CANCEL PROC NEAR
        MOV WORD PTR [SKK_COUNT],0
        MOV WORD PTR [SKK_INDEX],0
        MOV BYTE PTR [SKK_MISS],0
        MOV BYTE PTR [SKK_VALUE_LEN],0
        RET
SKK_CANCEL ENDP

; Replace the reading only at commit, not when cycling candidates.
SKK_ACCEPT PROC NEAR
        CMP WORD PTR [SKK_COUNT],0
        JE SKK_ACCEPT_DONE
        CALL SKK_SELECTED
        MOV [FEP_COMP_LEN],CL
        XOR BX,BX
SKK_ACCEPT_COPY:
        MOV AL,[SI]
        MOV [FEP_COMP+BX],AL
        INC BX
        INC SI
        LOOP SKK_ACCEPT_COPY
SKK_ACCEPT_DONE:
        CALL SKK_CANCEL
        RET
SKK_ACCEPT ENDP
