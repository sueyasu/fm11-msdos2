; CONFIG.SYS selects a fixed geometry before COMMAND starts.
FEP_STATUS DB 1
FEP_STATUS_ACTIVE DB 0
FEP_STATUS_DIRTY DB 0
FEP_STATUS_ESC DB 0
FEP_STATUS_ATTR DB 7
FEP_STATUS_GFX DB 7
; +8 controls the ROM's PF key display, not application row reservation.
FEP_REGION DB 7,80,25,0,24,0,0
FEP_BOOT_POS DW 0
FEP_DRAW_POS DW 0
FEP_CLEAR DB 3,0,7
FEP_BLUE DB 1,0,0,0,1,80H,2,7FH,1,8FH,2
FEP_ATTRSEQ DB 1BH,'G',7

; Counted 09h payloads. JIS characters occupy two cell records.
; [英数] / [ひらがな], followed by composition and candidate information.
FEP_LABEL0 DB 0,24,5,24,7,12
           DB 7,'[',47H,31H,7,51H,47H,3FH,7,74H,7,']'
FEP_LABEL1 DB 0,24,9,24,7,20
           DB 7,'[',47H,24H,7,52H,47H,24H,7,69H
           DB 47H,24H,7,2CH,47H,24H,7,4AH,7,']'
FEP_WIDE_LABEL DB 0,24,5,24,7,12
           DB 7,'[',47H,41H,7,34H,47H,31H,7,51H,7,']'
FEP_CODE_FIELD DB 12,24,20,24,7,9,'KUTEN    '
FEP_READING_MARK DB 10,24,10,24,7,1,'>'
FEP_CAND_COUNT DB 43,24,53,24,7,11,'00000/00000'
FEP_DICT_FIELD DB 66,24,79,24,7,14,14 DUP(20H)
FEP_MISS_TEXT DB 43,24,50,24,7,8,'No match'
FEP_EDIT_RECT DB 12,24,12,24,7,0
FEP_EDIT_DATA DB 56 DUP(0)
FEP_LABELS DW OFFSET FEP_LABEL0,OFFSET FEP_LABEL1,OFFSET FEP_WIDE_LABEL

PUBLIC FEP_SET_STATUS,FEP_BOOT_STATUS
FEP_SET_STATUS PROC FAR
        MOV CS:[FEP_STATUS],AL
        RET
FEP_SET_STATUS ENDP
FEP_BOOT_STATUS PROC FAR
        PUSHF
        PUSH AX
        PUSH BX
        PUSH CX
        PUSH DX
        PUSH SI
        PUSH DS
        PUSH CS
        POP DS
        CMP BYTE PTR [JP_ACTIVE],0
        JE FEP_BOOT_DONE
        CMP BYTE PTR [FEP_STATUS],0
        JE FEP_BOOT_DONE
        ; 01h resets the cursor even when +9 requests no clear.
        ; Preserve the position of existing boot/configuration messages.
        MOV AX,000AH
        CALL DWORD PTR CS:[JP_CALL]
        JC FEP_BOOT_DONE
        CMP AL,24
        JB FEP_BOOT_SAVE
        MOV AL,23
FEP_BOOT_SAVE:
        MOV [FEP_BOOT_POS],AX
        MOV SI,OFFSET FEP_REGION
        MOV CX,7
        MOV AX,0001H
        CALL DWORD PTR CS:[JP_CALL]
        JC FEP_BOOT_DONE
        ; Verify the 24-line region and disabled PF display.
        MOV AX,000AH
        CALL DWORD PTR CS:[JP_CALL]
        JC FEP_BOOT_RESTORE
        MOV DX,0FC8AH
        IN AL,DX
        CMP AL,24
        JNE FEP_BOOT_RESTORE
        INC DX
        IN AL,DX
        OR AL,AL
        JNZ FEP_BOOT_RESTORE
        MOV BYTE PTR [FEP_STATUS_ACTIVE],1
        CALL FEP_STATUS_DRAW
FEP_BOOT_RESTORE:
        MOV AX,[FEP_BOOT_POS]
        CALL FEP_RESTORE_POS
FEP_BOOT_DONE:
        POP DS
        POP SI
        POP DX
        POP CX
        POP BX
        POP AX
        POPF
        RET
FEP_BOOT_STATUS ENDP

; Observe normal output, not FEP-generated drawing. Native clear commands
; may clear the physical screen despite the reserved scroll region.
FEP_STATUS_NOTE PROC NEAR
        CMP BYTE PTR [FEP_STATUS_ACTIVE],0
        JE FEP_NOTE_DONE

FEP_SYJ21:
        CMP BYTE PTR [JP_LEAD],0
        JNE FEP_NOTE_DONE

FEP_SYJ22:
        CMP BYTE PTR [FEP_STATUS_ESC],0
        JE FEP_NOTE_NORMAL
        MOV BYTE PTR [FEP_STATUS_ESC],0
        CMP AL,'*'
        JE FEP_NOTE_DIRTY
        CMP AL,'Y'
        JE FEP_NOTE_DIRTY
        RET
FEP_NOTE_NORMAL:
        CMP AL,1BH
        JNE FEP_NOTE_CLEAR
        MOV BYTE PTR [FEP_STATUS_ESC],1
        RET
FEP_NOTE_CLEAR:
        CMP AL,0CH
        JE FEP_NOTE_DIRTY
        CMP AL,16H
        JE FEP_NOTE_DIRTY
        CMP AL,1AH
        JNE FEP_NOTE_DONE
FEP_NOTE_DIRTY:
        MOV BYTE PTR [FEP_STATUS_DIRTY],1
FEP_NOTE_DONE:
        RET
FEP_STATUS_NOTE ENDP

; Repaint only at boot, mode change or explicit clear, not on each byte.
; 0Dh clears the reserved outside region; 09h draws JIS white glyphs;
; 15h fills only the blue plane, leaving white glyph red/green intact.
; Restore current graphics selection, console attribute and cursor.
; Stock ROM block/erase operations must not be assumed cursor-neutral.
FEP_STATUS_DRAW PROC NEAR
        PUSH AX
        PUSH BX
        PUSH CX
        PUSH DX
        PUSH SI
        CMP BYTE PTR [FEP_STATUS_ACTIVE],0
        JNE FEP_DRAW_QUERY
        JMP FEP_DRAW_DONE
FEP_DRAW_QUERY:
        MOV AX,000AH
        CALL DWORD PTR CS:[JP_CALL]
        JNC FEP_DRAW_ATTR
        JMP FEP_DRAW_DONE
FEP_DRAW_ATTR:
        MOV [FEP_DRAW_POS],AX
        MOV DX,0FC85H
        IN AL,DX
        MOV [FEP_ATTRSEQ+2],AL
        MOV AX,0024H
        CALL DWORD PTR CS:[JP_CALL]
        JNC FEP_DRAW_GFX
        JMP FEP_DRAW_DONE
FEP_DRAW_GFX:
        MOV [FEP_STATUS_GFX],AL
        ; Preserve page selection but enable all color planes for clear.
        AND AL,18H
        OR AL,7
        MOV AH,AL
        MOV AL,21H
        CALL DWORD PTR CS:[JP_CALL]
        JNC FEP_DRAW_OK1
        JMP FEP_DRAW_RESTORE
FEP_DRAW_OK1:
        MOV SI,OFFSET FEP_CLEAR
        MOV CX,3
        MOV AX,000DH
        CALL DWORD PTR CS:[JP_CALL]
        JNC FEP_DRAW_OK2
        JMP FEP_DRAW_RESTORE
FEP_DRAW_OK2:
        XOR BX,BX
        MOV BL,[FEP_MODE]
        SHL BX,1
        MOV SI,[FEP_LABELS+BX]
        XOR CX,CX
        MOV CL,[SI+5]
        ADD CX,6
        MOV AX,0009H
        CALL DWORD PTR CS:[JP_CALL]
        JNC FEP_DRAW_OK3
        JMP FEP_DRAW_RESTORE
FEP_DRAW_OK3:
        CMP BYTE PTR [FEP_CODE_N],0
        JE FEP_DRAW_NOT_CODE

FEP_SYJ23:
        MOV SI,OFFSET FEP_CODE_FIELD+11
        MOV CX,4
FEP_CODE_FIELD_CLEAR:
        MOV BYTE PTR [SI],' '
        INC SI
        LOOP FEP_CODE_FIELD_CLEAR
        MOV SI,OFFSET FEP_CODE_FIELD+11
        XOR BX,BX
        XOR CX,CX
        MOV CL,[FEP_CODE_N]
        DEC CX
        JCXZ FEP_DRAW_CODE
FEP_CODE_FIELD_COPY:
        MOV AL,[FEP_CODE_DIGITS+BX]
        MOV [SI],AL
        INC BX
        INC SI
        LOOP FEP_CODE_FIELD_COPY
FEP_DRAW_CODE:
        MOV SI,OFFSET FEP_CODE_FIELD
        MOV CX,15
        MOV AX,0007H
        CALL DWORD PTR CS:[JP_CALL]
        JMP FEP_DRAW_OK4
FEP_DRAW_NOT_CODE:
        CMP BYTE PTR [FEP_MODE],0
        JNE FEP_DRAW_KANA
        JMP FEP_DRAW_OK4
FEP_DRAW_KANA:
        CMP BYTE PTR [FEP_READING],0
        JE FEP_DRAW_EDIT
        MOV BYTE PTR [FEP_READING_MARK+6],'>'
        CMP BYTE PTR [FEP_OKURI_KEY],0
        JE FEP_MARK_CANDIDATE
        MOV BYTE PTR [FEP_READING_MARK+6],'+'
FEP_MARK_CANDIDATE:
        CMP WORD PTR [SKK_COUNT],0
        JE FEP_DRAW_MARK
        MOV BYTE PTR [FEP_READING_MARK+6],'*'
FEP_DRAW_MARK:
        MOV SI,OFFSET FEP_READING_MARK
        MOV CX,7
        MOV AX,0007H
        CALL DWORD PTR CS:[JP_CALL]
        JNC FEP_DRAW_EDIT
        JMP FEP_DRAW_RESTORE
FEP_DRAW_EDIT:
        CALL FEP_EDIT_DRAW
        CMP WORD PTR [SKK_COUNT],0
        JE FEP_DRAW_MISS

FEP_4J4:
        MOV AX,[SKK_INDEX]
        INC AX
        MOV SI,OFFSET FEP_CAND_COUNT+6
        CALL FEP_DECIMAL
        MOV AX,[SKK_COUNT]
        MOV SI,OFFSET FEP_CAND_COUNT+12
        CALL FEP_DECIMAL
        MOV SI,OFFSET FEP_CAND_COUNT
        MOV CX,17
        MOV AX,0007H
        CALL DWORD PTR CS:[JP_CALL]
        JNC FEP_DRAW_DICT
        JMP FEP_DRAW_RESTORE
FEP_DRAW_DICT:
        CALL FEP_DICT_NAME
        MOV SI,OFFSET FEP_DICT_FIELD
        MOV CX,20
        MOV AX,0007H
        CALL DWORD PTR CS:[JP_CALL]
        JNC FEP_DRAW_OK4
        JMP FEP_DRAW_RESTORE
FEP_DRAW_MISS:
        CMP BYTE PTR [SKK_MISS],0
        JE FEP_DRAW_OK4
        MOV SI,OFFSET FEP_MISS_TEXT
        MOV CX,14
        MOV AX,0007H
        CALL DWORD PTR CS:[JP_CALL]
        JC FEP_DRAW_RESTORE

FEP_DRAW_OK4:
        MOV AL,[FEP_STATUS_GFX]
        AND AL,18H
        OR AL,1
        MOV AH,AL
        MOV AL,21H
        CALL DWORD PTR CS:[JP_CALL]
        JC FEP_DRAW_RESTORE

FEP_DRAW_OK5:
        MOV SI,OFFSET FEP_BLUE
        MOV CX,11
        MOV AX,0015H
        CALL DWORD PTR CS:[JP_CALL]
        JC FEP_DRAW_RESTORE

FEP_DRAW_OK6:
        MOV BYTE PTR [FEP_STATUS_DIRTY],0
FEP_DRAW_RESTORE:
        MOV AH,[FEP_STATUS_GFX]
        MOV AL,21H
        CALL DWORD PTR CS:[JP_CALL]
        MOV SI,OFFSET FEP_ATTRSEQ
        MOV AX,0303H
        CALL DWORD PTR CS:[JP_CALL]
        MOV AX,[FEP_DRAW_POS]
        CALL FEP_RESTORE_POS
FEP_DRAW_DONE:
        POP SI
        POP DX
        POP CX
        POP BX
        POP AX
        RET
FEP_STATUS_DRAW ENDP

; AX=column:row returned by 0Ah. Use the native absolute position
; sequence, not DOS CON output (which would reenter ANSI/FEP).
; HWOUT preserves AX, but use BX to retain both coordinates.
FEP_RESTORE_POS PROC NEAR
        PUSH BX
        MOV BX,AX
        MOV AL,12H
        CALL DWORD PTR CS:[HWOUT]
        JC FEP_POS_DONE
        MOV AL,BH
        CALL DWORD PTR CS:[HWOUT]
        JC FEP_POS_DONE
        MOV AL,BL
        CALL DWORD PTR CS:[HWOUT]
FEP_POS_DONE:
        POP BX
        RET
FEP_RESTORE_POS ENDP

; Display composition and incomplete roman prefix as 09h records.
; Candidate bytes are validated by SKK_LOAD; ordinary reading is kana/ASCII.
; Each byte consumes one text cell. No normal CON output; the outer
; status redraw restores the cursor even if the ROM changes it.
FEP_EDIT_DRAW PROC NEAR
        PUSH DI
        MOV SI,OFFSET FEP_COMP
        XOR CX,CX
        MOV CL,[FEP_COMP_LEN]
        CMP WORD PTR [SKK_COUNT],0
        JE FEP_EDIT_SOURCE
        CALL SKK_SELECTED
        CMP CX,28
        JBE FEP_EDIT_SOURCE
        MOV CX,28
FEP_EDIT_SOURCE:
        MOV BX,SI
        XOR SI,SI
        XOR DI,DI
        OR CX,CX
        JNZ FEP_EDIT_SCAN
        JMP NEAR PTR FEP_EDIT_ROM
FEP_EDIT_SCAN:
        MOV AL,[BX+SI]
        INC SI
        CMP AL,81H
        JB FEP_EDIT_ASCII

FEP_EDIT_DBCS:
        ; Convert lead and trail to JIS row/cell.
        MOV AH,AL
        CMP AH,0E0H
        JB FEP_EDIT_LEAD_LOW
        SUB AH,0C1H
        JMP SHORT FEP_EDIT_ROW
FEP_EDIT_LEAD_LOW:
        SUB AH,81H
FEP_EDIT_ROW:
        SHL AH,1
        ADD AH,21H
        MOV AL,[BX+SI]
        INC SI
        CMP AL,9FH
        JB FEP_EDIT_ODD
        INC AH
        SUB AL,7EH
        JMP SHORT FEP_EDIT_PAIR
FEP_EDIT_ODD:
        CMP AL,7FH
        JB FEP_EDIT_LOW
        DEC AL
FEP_EDIT_LOW:
        SUB AL,1FH
FEP_EDIT_PAIR:
        MOV BYTE PTR [FEP_EDIT_DATA+DI],47H
        MOV [FEP_EDIT_DATA+DI+1],AH
        ADD DI,2
        DEC CX
FEP_EDIT_ASCII:
        MOV BYTE PTR [FEP_EDIT_DATA+DI],7
        MOV [FEP_EDIT_DATA+DI+1],AL
        ADD DI,2
        DEC CX
        JZ FEP_EDIT_ROM
        JMP NEAR PTR FEP_EDIT_SCAN
FEP_EDIT_ROM:
        XOR SI,SI
        XOR CX,CX
        MOV CL,[FEP_LEN]
        JCXZ FEP_EDIT_SEND
FEP_EDIT_ROM_LOOP:
        MOV AL,[FEP_ROM+SI]
        MOV BYTE PTR [FEP_EDIT_DATA+DI],7
        MOV [FEP_EDIT_DATA+DI+1],AL
        INC SI
        ADD DI,2
        LOOP FEP_EDIT_ROM_LOOP
FEP_EDIT_SEND:
        OR DI,DI
        JZ FEP_EDIT_DONE
        MOV AX,DI
        MOV [FEP_EDIT_RECT+5],AL
        SHR AL,1
        ADD AL,11
        MOV [FEP_EDIT_RECT+2],AL
        MOV CX,DI
        ADD CX,6
        MOV SI,OFFSET FEP_EDIT_RECT
        MOV AX,0009H
        CALL DWORD PTR CS:[JP_CALL]
FEP_EDIT_DONE:
        POP DI
        RET
FEP_EDIT_DRAW ENDP

; Format current physical drive and compact 8.3 name, padded to 14
; columns, at the right edge of the same reserved row.
FEP_DICT_NAME PROC NEAR
        MOV SI,OFFSET FEP_DICT_FIELD+6
        MOV CX,14
FEP_DICT_CLEAR:
        MOV BYTE PTR [SI],' '
        INC SI
        LOOP FEP_DICT_CLEAR
        MOV SI,OFFSET FEP_DICT_FIELD+6
        MOV AL,[SKK_UNIT]
        ADD AL,'A'
        MOV [SI],AL
        MOV BYTE PTR [SI+1],':'
        ADD SI,2
        XOR BX,BX
FEP_DICT_STEM:
        CMP BX,8
        JAE FEP_DICT_EXT
        MOV AL,[SKK_NAME+BX]
        CMP AL,' '
        JE FEP_DICT_EXT
        MOV [SI],AL
        INC SI
        INC BX
        JMP SHORT FEP_DICT_STEM
FEP_DICT_EXT:
        CMP BYTE PTR [SKK_NAME+8],' '
        JE FEP_DICT_DONE
        MOV BYTE PTR [SI],'.'
        INC SI
        MOV BX,8
FEP_DICT_EXT_LOOP:
        CMP BX,11
        JAE FEP_DICT_DONE
        MOV AL,[SKK_NAME+BX]
        CMP AL,' '
        JE FEP_DICT_DONE
        MOV [SI],AL
        INC SI
        INC BX
        JMP SHORT FEP_DICT_EXT_LOOP
FEP_DICT_DONE:
        ; SI is one past the name. Move backwards to right-align it.
        MOV BX,OFFSET FEP_DICT_FIELD+20
        CMP SI,BX
        JE FEP_DICT_ALIGNED
FEP_DICT_SHIFT:
        DEC SI
        DEC BX
        MOV AL,[SI]
        MOV [BX],AL
        MOV BYTE PTR [SI],' '
        CMP SI,OFFSET FEP_DICT_FIELD+6
        JA FEP_DICT_SHIFT
FEP_DICT_ALIGNED:
        RET
FEP_DICT_NAME ENDP

; Write five unsigned decimal digits right aligned (space padding).
; AX=value, DS:SI=destination; preserve DI/ES and all other registers.
FEP_DECIMAL PROC NEAR
        PUSH AX
        PUSH BX
        PUSH CX
        PUSH DX
        PUSH SI
        ADD SI,4
        MOV BX,10
        MOV CX,5
FEP_DEC_DIGIT:
        XOR DX,DX
        DIV BX
        ADD DL,'0'
        MOV [SI],DL
        DEC SI
        DEC CX
        JZ FEP_DEC_DONE
        OR AX,AX
        JNZ FEP_DEC_DIGIT
FEP_DEC_PAD:
        MOV BYTE PTR [SI],' '
        DEC SI
        LOOP FEP_DEC_PAD
FEP_DEC_DONE:
        POP SI
        POP DX
        POP CX
        POP BX
        POP AX
        RET
FEP_DECIMAL ENDP
