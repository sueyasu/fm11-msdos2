; Resident Japanese CON input filter, foreground only.
; All output bytes for one raw key are staged before publication.
; FEP_READ preserves BX/CX/DX/SI/DI/BP/DS/ES; AL byte, CF empty.
FEP_MODE DB 0
FEP_CODE_N DB 0           ; 0 inactive; 1..5 entering four decimal digits
FEP_CODE_DIGITS DB 4 DUP(0)
FEP_OKURI_KEY DB 0
FEP_OKURI_POS DB 0
FEP_READING DB 0          ; uppercase-started conversion composition
FEP_LEN DB 0
FEP_ROM DB 4 DUP(0)
FEP_POS DB 0
FEP_COUNT DB 0
FEP_QUEUE DB 64 DUP(0)
FEP_COMP_LEN DB 0
FEP_COMP DB 48 DUP(0)     ; input limit remains 24; accepted stem + suffix
FEP_RAWKEY DB 0
FEP_KEY DB 0
FEP_TABLE:
        INCLUDE ROMAJI.INC

; Printable ASCII 20h..7Eh, JIS-compatible fullwidth equivalents.
FEP_WIDE_TABLE:
        DW 8140H,8149H,8168H,8194H,8190H,8193H,8195H,8166H
        DW 8169H,816AH,8196H,817BH,8143H,817CH,8144H,815EH
        DW 824FH,8250H,8251H,8252H,8253H,8254H,8255H,8256H
        DW 8257H,8258H,8146H,8147H,8183H,8181H,8184H,8148H
        DW 8197H,8260H,8261H,8262H,8263H,8264H,8265H,8266H
        DW 8267H,8268H,8269H,826AH,826BH,826CH,826DH,826EH
        DW 826FH,8270H,8271H,8272H,8273H,8274H,8275H,8276H
        DW 8277H,8278H,8279H,816DH,818FH,816EH,814FH,8151H
        DW 814DH,8281H,8282H,8283H,8284H,8285H,8286H,8287H
        DW 8288H,8289H,828AH,828BH,828CH,828DH,828EH,828FH
        DW 8290H,8291H,8292H,8293H,8294H,8295H,8296H,8297H
        DW 8298H,8299H,829AH,816FH,8162H,8170H,8160H

; z-prefix commands: key, lead byte, trail byte. Zero terminator.
FEP_Z_TABLE:
        DB 'h',81H,0A9H,'j',81H,0ABH,'k',81H,0AAH,'l',81H,0A8H
        DB '/',81H,45H,',',81H,64H,'.',81H,63H,'-',81H,60H
        DB '[',81H,77H,']',81H,78H,0

FEP_READ PROC NEAR
        PUSH BX
        PUSH CX
        PUSH DX
        PUSH SI
        PUSH DI
        PUSH BP
FEP_NEXT:
        MOV AL,[FEP_POS]
        CMP AL,[FEP_COUNT]
        JB FEP_POP
        MOV BYTE PTR [FEP_POS],0
        MOV BYTE PTR [FEP_COUNT],0
        CMP BYTE PTR [IRQEN],0
        JE FEP_POLL
        ; FEP_FEED/FEP_MATCH use SI for the romaji table. Select CON
        ; again for EVERY raw FIFO read, including prefix-only retries.
        XOR SI,SI
        CALL FIFOGET
        JMP SHORT FEP_RAW
FEP_POLL:
        CALL DWORD PTR CS:[HWIN]
FEP_RAW:
        JC FEP_EMPTY
        CALL FEP_INPUT
        JMP FEP_NEXT
FEP_POP:
        XOR BX,BX
        MOV BL,[FEP_POS]
        MOV AL,[FEP_QUEUE+BX]
        INC BYTE PTR [FEP_POS]
        CLC
        JMP SHORT FEP_RETURN
FEP_EMPTY:
        STC
FEP_RETURN:
        POP BP
        POP DI
        POP SI
        POP DX
        POP CX
        POP BX
        RET
FEP_READ ENDP

; JP-5A: only committed bytes are exposed through PEEKKEY.
; In kana mode with reserved status row, FEP_FEED produces a per-key
; staging sequence; append it to the composition or publish on commit.
; No DOS calls, no cursor movement, no partial DBCS admission.
FEP_INPUT PROC NEAR
        MOV [FEP_RAWKEY],AL
        CMP BYTE PTR [FEP_STATUS_ACTIVE],0
        JE FEP_IN_LOCAL1
        JMP FEP_INPUT_ACTIVE
FEP_IN_LOCAL1:
        CALL FEP_FEED
        RET
FEP_INPUT_ACTIVE:
        CMP BYTE PTR [FEP_CODE_N],0
        JE FEP_INPUT_NORMAL
        CMP AL,1CH
        JE FEP_CODE_SWITCH
        CALL FEP_CODE_KEY
        JMP FEP_INPUT_DRAW
FEP_CODE_SWITCH:
        MOV BYTE PTR [FEP_CODE_N],0
FEP_INPUT_NORMAL:
        CMP AL,1CH
        JE FEP_IN_LOCAL2
        JMP FEP_INPUT_MODE
FEP_IN_LOCAL2:
        CALL FEP_FLUSH_ROM
        CALL FEP_COMMIT_PREFIX
        MOV AL,1CH
        CALL FEP_FEED
        JMP FEP_INPUT_DRAW
FEP_INPUT_MODE:
        CMP BYTE PTR [FEP_MODE],2
        JNE FEP_INPUT_NOT_WIDE
        CALL FEP_FEED
        JMP FEP_INPUT_DRAW
FEP_INPUT_NOT_WIDE:
        CMP BYTE PTR [FEP_MODE],0
        JE FEP_IN_LOCAL3
        JMP FEP_INPUT_KANA
FEP_IN_LOCAL3:
        CALL FEP_FEED
        RET
FEP_INPUT_KANA:
        CALL FEP_Z_COMMAND
        JNC FEP_INPUT_NOT_Z
        CMP BYTE PTR [FEP_READING],0
        JE FEP_INPUT_Z_DONE
        CALL FEP_ABSORB
FEP_INPUT_Z_DONE:
        JMP FEP_INPUT_DRAW
FEP_INPUT_NOT_Z:
        CMP AL,'L'
        JNE FEP_INPUT_NOT_WIDE_START
        CALL FEP_FLUSH_ROM
        CALL FEP_COMMIT_PREFIX
        MOV BYTE PTR [FEP_MODE],2
        JMP FEP_INPUT_DRAW
FEP_INPUT_NOT_WIDE_START:
        CMP AL,11H              ; Ctrl-Q: decimal kuten entry
        JNE FEP_INPUT_NOT_CODE
        CALL FEP_FLUSH_ROM
        CALL FEP_COMMIT_PREFIX
        MOV BYTE PTR [FEP_CODE_N],1
        JMP FEP_INPUT_DRAW
FEP_INPUT_NOT_CODE:
        CMP AL,'A'
        JB FEP_INPUT_NOT_UPPER
        CMP AL,'Z'
        JA FEP_INPUT_NOT_UPPER
        JMP FEP_INPUT_UPPER
FEP_INPUT_NOT_UPPER:
        CMP AL,'q'              ; SKK: commit reading as katakana
        JNE FEP_INPUT_NOT_Q
        JMP FEP_INPUT_KATA
FEP_INPUT_NOT_Q:
        CMP AL,'l'              ; SKK: return to ASCII
        JNE FEP_INPUT_NOT_L
        JMP FEP_INPUT_LATIN
FEP_INPUT_NOT_L:
        CMP AL,1BH
        JNE FEP_IN_LOCAL4
        JMP FEP_INPUT_ESC
FEP_IN_LOCAL4:
        CMP AL,3
        JNE FEP_IN_LOCAL5
        JMP FEP_INPUT_CANCEL
FEP_IN_LOCAL5:
        CMP AL,18H
        JNE FEP_IN_LOCAL6
        JMP FEP_INPUT_CANCEL
FEP_IN_LOCAL6:
        CMP AL,8
        JNE FEP_IN_LOCAL7
        JMP FEP_INPUT_BS
FEP_IN_LOCAL7:
        CMP AL,7FH
        JNE FEP_IN_LOCAL8
        JMP FEP_INPUT_BS
FEP_IN_LOCAL8:
        CMP AL,0DH
        JNE FEP_IN_LOCAL9
        JMP FEP_INPUT_CONFIRM
FEP_IN_LOCAL9:
        CMP AL,20H
        JNE FEP_IN_LOCAL10
        JMP FEP_INPUT_CONVERT
FEP_IN_LOCAL10:
        CMP AL,10H             ; retain Ctrl-P as an alias
        JE FEP_INPUT_PREV
        CMP AL,'x'             ; SKK previous candidate
        JNE FEP_IN_NOT_PREV
FEP_INPUT_PREV:
        CMP WORD PTR [SKK_COUNT],0
        JE FEP_IN_NOT_PREV
        MOV AL,1
        CALL SKK_MOVE
        JMP FEP_INPUT_DRAW
FEP_IN_NOT_PREV:
        CMP AL,21H
        JAE FEP_IN_LOCAL11
        JMP FEP_INPUT_CONTROL
FEP_IN_LOCAL11:
        CMP AL,80H
        JAE FEP_4J1
        JMP NEAR PTR FEP_INPUT_TEXT
FEP_4J1:
        JMP FEP_INPUT_CONTROL
FEP_INPUT_UPPER:
        CMP BYTE PTR [FEP_READING],0
        JE FEP_4J2
        JMP NEAR PTR FEP_UPPER_READING
FEP_4J2:
        ; Finish preceding ordinary prefix before starting a reading.
        CALL FEP_FLUSH_ROM
        MOV BYTE PTR [FEP_READING],1
        ; Flush bytes must remain committed, not be absorbed into
        ; the new reading. Save them on stack while staging this key.
        MOV AX,[FEP_COUNT]
        XOR AH,AH
        PUSH AX
        MOV AX,WORD PTR [FEP_QUEUE]
        PUSH AX
        MOV AX,WORD PTR [FEP_QUEUE+2]
        PUSH AX
        MOV BYTE PTR [FEP_COUNT],0
        MOV AL,[FEP_RAWKEY]
        CALL FEP_FEED
        CALL FEP_ABSORB
        POP AX
        MOV WORD PTR [FEP_QUEUE+2],AX
        POP AX
        MOV WORD PTR [FEP_QUEUE],AX
        POP AX
        MOV [FEP_COUNT],AL
        JMP FEP_INPUT_DRAW
FEP_UPPER_READING:
        CMP WORD PTR [SKK_COUNT],0
        JE JP5OKJ1
        JMP NEAR PTR FEP_4J3
JP5OKJ1:
        CMP BYTE PTR [FEP_OKURI_KEY],0
        JNE FEP_OKURI_FEED
        CALL FEP_FLUSH_ROM
        CALL FEP_ABSORB
        CMP BYTE PTR [FEP_READING],0
        JE FEP_OKURI_DIRECT
        MOV AL,[FEP_COMP_LEN]
        OR AL,AL
        JZ FEP_OKURI_FEED
        CMP AL,22
        JA FEP_OKURI_FEED
        MOV [FEP_OKURI_POS],AL
        MOV AL,[FEP_RAWKEY]
        SUB AL,'A'
        ADD AL,80H
        MOV [FEP_OKURI_KEY],AL
FEP_OKURI_FEED:
        JMP NEAR PTR FEP_INPUT_TEXT
FEP_OKURI_DIRECT:
        MOV AL,[FEP_RAWKEY]
        CALL FEP_FEED
        JMP FEP_INPUT_DRAW
FEP_4J3:
        CALL FEP_COMMIT_PREFIX
        MOV BYTE PTR [FEP_READING],1
        ; Uppercase consonants usually leave a prefix; a vowel
        ; produces two bytes. Keep committed candidate separate.
        MOV AL,[FEP_COUNT]
        XOR AH,AH
        PUSH AX
        MOV AL,[FEP_RAWKEY]
        CALL FEP_FEED
        POP BX
        MOV AL,[FEP_COUNT]
        SUB AL,BL
        MOV [FEP_COMP_LEN],AL
        XOR CX,CX
        MOV CL,AL
        XOR SI,SI
        JCXZ FEP_UPPER_DONE
FEP_UPPER_COPY:
        MOV AL,[FEP_QUEUE+BX+SI]
        MOV [FEP_COMP+SI],AL
        INC SI
        LOOP FEP_UPPER_COPY
FEP_UPPER_DONE:
        MOV [FEP_COUNT],BL
        JMP FEP_INPUT_DRAW
FEP_INPUT_TEXT:
        CMP WORD PTR [SKK_COUNT],0
        JE FEP_TEXT_FEED
        ; Ordinary typing accepts the selected candidate, then
        ; resumes direct kana input. FEP_FEED appends to the queue.
        CALL FEP_COMMIT_PREFIX
FEP_TEXT_FEED:
        CALL SKK_CANCEL
        MOV AL,[FEP_RAWKEY]
        CALL FEP_FEED
        CMP BYTE PTR [FEP_READING],0
        JE FEP_TEXT_DONE
        CALL FEP_ABSORB
        CALL FEP_OKURI_AUTO
FEP_TEXT_DONE:
        JMP FEP_INPUT_DRAW
FEP_INPUT_ESC:
        CMP WORD PTR [SKK_COUNT],0
        JE FEP_ESC_READING
        CALL SKK_CANCEL
        JMP FEP_INPUT_DRAW
FEP_ESC_READING:
        MOV AL,[FEP_READING]
        OR AL,[FEP_LEN]
        JNZ FEP_IN_LOCAL12
        JMP FEP_INPUT_PLAIN
FEP_IN_LOCAL12:
        CALL FEP_DISCARD
        JMP FEP_INPUT_DRAW
FEP_INPUT_CANCEL:
        CALL FEP_DISCARD
        JMP FEP_INPUT_PLAIN_DRAW
FEP_INPUT_BS:
        CMP WORD PTR [SKK_COUNT],0
        JE FEP_BS_READING
        CALL SKK_CANCEL
        JMP FEP_INPUT_DRAW
FEP_BS_READING:
        CALL SKK_CANCEL
        CMP BYTE PTR [FEP_LEN],0
        JE FEP_IN_LOCAL13
        JMP FEP_INPUT_EDIT_ROM
FEP_IN_LOCAL13:
        XOR BX,BX
        MOV BL,[FEP_COMP_LEN]
        OR BL,BL
        JNZ FEP_IN_LOCAL14
        CMP BYTE PTR [FEP_READING],0
        JE FEP_BS_PLAIN
        MOV BYTE PTR [FEP_READING],0
        JMP FEP_INPUT_DRAW
FEP_BS_PLAIN:
        JMP FEP_INPUT_PLAIN
FEP_IN_LOCAL14:
        ; Scan from the beginning; a trail byte can equal a lead.
        XOR SI,SI
FEP_BS_SCAN:
        MOV DI,SI
        MOV AL,[FEP_COMP+SI]
        INC SI
        CMP AL,81H
        JB FEP_BS_NEXT
        CMP AL,9FH
        JBE FEP_BS_PAIR
        CMP AL,0E0H
        JB FEP_BS_NEXT
        CMP AL,0EFH
        JA FEP_BS_NEXT
FEP_BS_PAIR:
        INC SI
FEP_BS_NEXT:
        CMP SI,BX
        JB FEP_BS_SCAN
        MOV AX,DI
        MOV [FEP_COMP_LEN],AL
        CMP AL,[FEP_OKURI_POS]
        JA FEP_BS_OKURI_DONE
        MOV BYTE PTR [FEP_OKURI_KEY],0
        MOV BYTE PTR [FEP_OKURI_POS],0
FEP_BS_OKURI_DONE:
        JMP FEP_INPUT_DRAW
FEP_INPUT_EDIT_ROM:
        DEC BYTE PTR [FEP_LEN]
        JNZ FEP_BS_OKURI_DONE
        MOV AL,[FEP_COMP_LEN]
        CMP AL,[FEP_OKURI_POS]
        JA FEP_BS_OKURI_DONE
        MOV BYTE PTR [FEP_OKURI_KEY],0
        MOV BYTE PTR [FEP_OKURI_POS],0
        JMP FEP_INPUT_DRAW
FEP_INPUT_CONVERT:
        CMP WORD PTR [SKK_COUNT],0
        JE FEP_CONVERT_NEW
        XOR AL,AL
        CALL SKK_MOVE
FEP_CONVERT_DRAW:
        JMP FEP_INPUT_DRAW
FEP_CONVERT_NEW:
        CMP BYTE PTR [FEP_READING],0
        JNE FEP_CONVERT_READING
        JMP FEP_INPUT_CONTROL
FEP_CONVERT_READING:
        MOV AL,[FEP_COMP_LEN]
        OR AL,[FEP_LEN]
        JNZ FEP_CONVERT_HAVE
        JMP FEP_INPUT_DRAW
FEP_CONVERT_HAVE:
        CALL FEP_FLUSH_ROM
        CALL FEP_ABSORB
        CMP BYTE PTR [FEP_COUNT],0
        JNE FEP_CONVERT_DRAW
        CALL SKK_LOOKUP
        JMP FEP_INPUT_DRAW
FEP_INPUT_KATA:
        ; Use the original reading even if a kanji candidate is selected.
        CALL SKK_CANCEL
        CALL FEP_FLUSH_ROM
        ; If the pending prefix would overflow composition, commit
        ; first, then transform the resulting queue in place instead.
        CALL FEP_COMMIT_PREFIX
        XOR SI,SI
        XOR CX,CX
        MOV CL,[FEP_COUNT]
        CALL FEP_KATA_QUEUE
        JMP FEP_INPUT_DRAW
FEP_INPUT_LATIN:
        CALL FEP_FLUSH_ROM
        CALL FEP_COMMIT_PREFIX
        MOV BYTE PTR [FEP_MODE],0
        JMP FEP_INPUT_DRAW
FEP_INPUT_CONFIRM:
        MOV AL,[FEP_READING]
        OR AL,AL
        JNZ FEP_CONFIRM_READING
        JMP FEP_INPUT_CONTROL
FEP_CONFIRM_READING:
        MOV AL,[FEP_COMP_LEN]
        OR AL,[FEP_LEN]
        JNZ FEP_IN_LOCAL15
        MOV BYTE PTR [FEP_READING],0
        JMP FEP_INPUT_DRAW
FEP_IN_LOCAL15:
        CALL FEP_FLUSH_ROM
        CALL FEP_COMMIT_PREFIX
        JMP FEP_INPUT_DRAW
FEP_INPUT_CONTROL:
        CALL FEP_FLUSH_ROM
        CALL FEP_COMMIT_PREFIX
FEP_INPUT_PLAIN_DRAW:
        MOV AL,[FEP_RAWKEY]
        CALL FEP_FEED
        JMP FEP_INPUT_DRAW
FEP_INPUT_PLAIN:
        MOV AL,[FEP_RAWKEY]
        CALL FEP_FEED
        RET
FEP_INPUT_DRAW:
        CALL FEP_STATUS_DRAW
        RET
FEP_INPUT ENDP

; Automatic conversion once the first okuri syllable is complete.
FEP_OKURI_AUTO PROC NEAR
        CMP BYTE PTR [FEP_OKURI_KEY],0
        JE FEP_OKURI_AUTO_DONE
        CMP BYTE PTR [FEP_LEN],0
        JNE FEP_OKURI_AUTO_DONE
        MOV AL,[FEP_COMP_LEN]
        CMP AL,[FEP_OKURI_POS]
        JBE FEP_OKURI_AUTO_DONE
        CALL SKK_LOOKUP
FEP_OKURI_AUTO_DONE:
        RET
FEP_OKURI_AUTO ENDP

FEP_DISCARD PROC NEAR
        MOV BYTE PTR [FEP_OKURI_KEY],0
        MOV BYTE PTR [FEP_OKURI_POS],0
        MOV BYTE PTR [FEP_CODE_N],0
        MOV BYTE PTR [FEP_READING],0
        CALL SKK_CANCEL
        MOV BYTE PTR [FEP_LEN],0
        MOV BYTE PTR [FEP_COMP_LEN],0
        RET
FEP_DISCARD ENDP

; Append per-key output if it fits. Otherwise publish old composition
; plus this key atomically. No byte of a pair is lost at the boundary.
FEP_ABSORB PROC NEAR
        XOR AX,AX
        MOV AL,[FEP_COMP_LEN]
        ADD AL,[FEP_COUNT]
        CMP AL,24
        JBE FEP_ABSORB_FITS
        CALL FEP_COMMIT_PREFIX
        RET
FEP_ABSORB_FITS:
        XOR BX,BX
        MOV BL,[FEP_COMP_LEN]
        XOR SI,SI
        XOR CX,CX
        MOV CL,[FEP_COUNT]
        JCXZ FEP_ABSORB_DONE
FEP_ABSORB_COPY:
        MOV AL,[FEP_QUEUE+SI]
        MOV [FEP_COMP+BX],AL
        INC BX
        INC SI
        LOOP FEP_ABSORB_COPY
        MOV AX,BX
        MOV [FEP_COMP_LEN],AL
        MOV BYTE PTR [FEP_COUNT],0
FEP_ABSORB_DONE:
        RET
FEP_ABSORB ENDP

; Prepend composition to existing per-key staging (e.g. trailing n).
; Maximum 46 + 8 + 1 bytes, within 64-byte queue. Copy backward.
FEP_COMMIT_PREFIX PROC NEAR
        MOV BYTE PTR [FEP_READING],0
        CALL SKK_ACCEPT
        MOV BYTE PTR [FEP_OKURI_KEY],0
        MOV BYTE PTR [FEP_OKURI_POS],0
        XOR BX,BX
        MOV BL,[FEP_COMP_LEN]
        OR BX,BX
        JNZ FEP_SYJ1
        JMP NEAR PTR FEP_COMMIT_DONE
FEP_SYJ1:
        XOR CX,CX
        MOV CL,[FEP_COUNT]
        MOV SI,CX
        MOV DI,CX
        ADD DI,BX
        JCXZ FEP_COMMIT_COPY
FEP_COMMIT_SHIFT:
        DEC SI
        DEC DI
        MOV AL,[FEP_QUEUE+SI]
        MOV [FEP_QUEUE+DI],AL
        LOOP FEP_COMMIT_SHIFT
FEP_COMMIT_COPY:
        ADD [FEP_COUNT],BL
        MOV CX,BX
        XOR SI,SI
FEP_COMMIT_LOOP:
        MOV AL,[FEP_COMP+SI]
        MOV [FEP_QUEUE+SI],AL
        INC SI
        LOOP FEP_COMMIT_LOOP
        MOV BYTE PTR [FEP_COMP_LEN],0
FEP_COMMIT_DONE:
        RET
FEP_COMMIT_PREFIX ENDP

; AL=raw key, queue empty on entry. No DOS calls.
FEP_FEED PROC NEAR
        MOV [FEP_KEY],AL
        CMP AL,1CH              ; Ctrl-backslash
        JNE FEP_NOT_SWITCH
        CMP BYTE PTR [JP_ACTIVE],0
        JNE FEP_SWITCH_OK
        JMP FEP_LITERAL
FEP_SWITCH_OK:
        CALL FEP_FLUSH_ROM
        CMP BYTE PTR [FEP_MODE],2
        JNE FEP_SWITCH_TOGGLE
        MOV BYTE PTR [FEP_MODE],1
        RET
FEP_SWITCH_TOGGLE:
        INC BYTE PTR [FEP_MODE]
        CMP BYTE PTR [FEP_MODE],2
        JB FEP_FEED_DONE
        MOV BYTE PTR [FEP_MODE],0
FEP_FEED_DONE:
        RET
FEP_NOT_SWITCH:
        CMP BYTE PTR [FEP_MODE],2
        JNE FEP_FEED_NOT_WIDE
        JMP FEP_WIDE_KEY
FEP_FEED_NOT_WIDE:
        CMP BYTE PTR [FEP_MODE],0
        JNE FEP_MODE_ON
        JMP FEP_LITERAL
FEP_MODE_ON:
        CALL FEP_Z_COMMAND
        JNC FEP_FEED_NOT_Z
        RET
FEP_FEED_NOT_Z:
        CMP AL,'L'
        JNE FEP_FEED_NOT_WIDE_START
        CALL FEP_FLUSH_ROM
        MOV BYTE PTR [FEP_MODE],2
        RET
FEP_FEED_NOT_WIDE_START:
        CMP AL,'l'
        JNE FEP_FEED_NOT_L
        CALL FEP_FLUSH_ROM
        MOV BYTE PTR [FEP_MODE],0
        RET
FEP_FEED_NOT_L:
        CMP AL,3                ; Ctrl-C cancels pending input
        JNE FEP_SYJ2
        JMP NEAR PTR FEP_CANCEL
FEP_SYJ2:
        CMP AL,18H              ; Ctrl-X
        JNE JP5OKJ2
        JMP NEAR PTR FEP_CANCEL
JP5OKJ2:
        CMP AL,8
        JNE FEP_SYJ3
        JMP NEAR PTR FEP_BACK
FEP_SYJ3:
        CMP AL,7FH
        JE FEP_BACK
        CMP AL,27H              ; n' explicitly commits n
        JE FEP_SYJ4
        JMP NEAR PTR FEP_LETTER
FEP_SYJ4:
        CMP BYTE PTR [FEP_LEN],1
        JE FEP_APOS_LEN
        JMP FEP_OTHER
FEP_APOS_LEN:
        CMP BYTE PTR [FEP_ROM],'n'
        JE FEP_APOS_N
        JMP FEP_OTHER
FEP_APOS_N:
        CALL FEP_N
        MOV BYTE PTR [FEP_LEN],0
        RET
FEP_CANCEL:
        MOV BYTE PTR [FEP_LEN],0
        JMP FEP_LITERAL
FEP_BACK:
        CMP BYTE PTR [FEP_LEN],0
        JNE FEP_BACK_PENDING
        JMP FEP_LITERAL
FEP_BACK_PENDING:
        DEC BYTE PTR [FEP_LEN]
        RET
FEP_LETTER:
        CMP AL,'A'
        JAE FEP_UPPER_CHECK
        JMP FEP_OTHER
FEP_UPPER_CHECK:
        CMP AL,'Z'
        JA FEP_LOWER
        ADD AL,20H
FEP_LOWER:
        CMP AL,'a'
        JAE FEP_Z_CHECK
        JMP FEP_OTHER
FEP_Z_CHECK:
        CMP AL,'z'
        JBE FEP_IS_LETTER
        JMP FEP_OTHER
FEP_IS_LETTER:
        MOV [FEP_KEY],AL
        ; n + consonant except y/n: commit n then process consonant.
        CMP BYTE PTR [FEP_LEN],1
        JE FEP_SYJ5
        JMP NEAR PTR FEP_APPEND
FEP_SYJ5:
        CMP BYTE PTR [FEP_ROM],'n'
        JNE FEP_DOUBLE
        CMP AL,'n'
        JE FEP_APPEND
        CMP AL,'y'
        JE FEP_APPEND
        CALL FEP_VOWEL
        JZ FEP_APPEND
        CALL FEP_N
        MOV BYTE PTR [FEP_LEN],0
        JMP SHORT FEP_APPEND
FEP_DOUBLE:
        CMP AL,[FEP_ROM]
        JNE FEP_APPEND
        CALL FEP_VOWEL
        JZ FEP_APPEND
        ; doubled consonant: small tsu, keep the second consonant.
        MOV AL,35             ; C1-9F+1 = 35
        CALL FEP_KANA
        MOV BYTE PTR [FEP_LEN],0
FEP_APPEND:
        XOR BX,BX
        MOV BL,[FEP_LEN]
        MOV AL,[FEP_KEY]
        MOV [FEP_ROM+BX],AL
        INC BYTE PTR [FEP_LEN]
        CALL FEP_MATCH
        RET
FEP_OTHER:
        CALL FEP_FLUSH_ROM
        MOV AL,[FEP_KEY]
        MOV AH,41H
        CMP AL,','
        JE FEP_PUNCT
        MOV AH,42H
        CMP AL,'.'
        JE FEP_PUNCT
        MOV AH,5BH
        CMP AL,'-'
        JE FEP_PUNCT
        MOV AH,75H
        CMP AL,'['
        JE FEP_PUNCT
        MOV AH,76H
        CMP AL,']'
        JNE FEP_LITERAL
FEP_PUNCT:
        MOV AL,81H
        CALL FEP_PUT
        MOV AL,AH
        CALL FEP_PUT
        RET
FEP_LITERAL:
        MOV AL,[FEP_KEY]
        CALL FEP_PUT
        RET
FEP_FEED ENDP

; AL=raw key. CF set when z + symbol was consumed.
FEP_Z_COMMAND PROC NEAR
        CMP BYTE PTR [FEP_LEN],1
        JE FEP_SYJ6
        JMP NEAR PTR FEP_Z_NO
FEP_SYJ6:
        CMP BYTE PTR [FEP_ROM],'z'
        JNE FEP_Z_NO
        MOV SI,OFFSET FEP_Z_TABLE
FEP_Z_SCAN:
        CMP BYTE PTR [SI],0
        JE FEP_Z_NO
        CMP AL,[SI]
        JE FEP_Z_FOUND
        ADD SI,3
        JMP SHORT FEP_Z_SCAN
FEP_Z_FOUND:
        MOV BYTE PTR [FEP_LEN],0
        MOV AL,[SI+1]
        CALL FEP_PUT
        MOV AL,[SI+2]
        CALL FEP_PUT
        STC
        RET
FEP_Z_NO:
        CLC
        RET
FEP_Z_COMMAND ENDP

; Fullwidth Latin input, only printable ASCII is converted.
; Ctrl-J and Ctrl-backslash return to hiragana, other controls pass.
FEP_WIDE_KEY PROC NEAR
        CMP AL,0AH
        JNE FEP_WIDE_PRINT
        MOV BYTE PTR [FEP_MODE],1
        RET
FEP_WIDE_PRINT:
        CMP AL,20H
        JB FEP_WIDE_LITERAL
        CMP AL,7EH
        JA FEP_WIDE_LITERAL
        SUB AL,20H
        XOR AH,AH
        MOV BX,AX
        SHL BX,1
        MOV AX,[FEP_WIDE_TABLE+BX]
        XCHG AL,AH
        CALL FEP_PUT
        MOV AL,AH
        CALL FEP_PUT
        RET
FEP_WIDE_LITERAL:
        CALL FEP_PUT
        RET
FEP_WIDE_KEY ENDP

; Decimal kuten input: Ctrl-Q then four digits KKTT then Enter.
; Backspace edits digits; Esc cancels. Reject unsupported rows and
; invalid cells without emitting a partial DBCS sequence.
FEP_CODE_KEY PROC NEAR
        CMP AL,1BH
        JNE FEP_SYJ7
        JMP NEAR PTR FEP_CODE_CANCEL
FEP_SYJ7:
        CMP AL,3
        JNE FEP_SYJ8
        JMP NEAR PTR FEP_CODE_CONTROL
FEP_SYJ8:
        CMP AL,18H
        JNE FEP_SYJ9
        JMP NEAR PTR FEP_CODE_CONTROL
FEP_SYJ9:
        CMP AL,8
        JNE JP5OKJ3
        JMP NEAR PTR FEP_CODE_BACK
JP5OKJ3:
        CMP AL,7FH
        JE FEP_CODE_BACK
        CMP AL,0DH
        JNE FEP_SYJ10
        JMP NEAR PTR FEP_CODE_ENTER
FEP_SYJ10:
        CMP AL,'0'
        JB FEP_CODE_DONE
        CMP AL,'9'
        JA FEP_CODE_DONE
        CMP BYTE PTR [FEP_CODE_N],5
        JAE FEP_CODE_DONE
        XOR BX,BX
        MOV BL,[FEP_CODE_N]
        DEC BX
        MOV [FEP_CODE_DIGITS+BX],AL
        INC BYTE PTR [FEP_CODE_N]
FEP_CODE_DONE:
        RET
FEP_CODE_BACK:
        CMP BYTE PTR [FEP_CODE_N],1
        JBE FEP_CODE_DONE
        DEC BYTE PTR [FEP_CODE_N]
        RET
FEP_CODE_CONTROL:
        MOV BYTE PTR [FEP_CODE_N],0
        CALL FEP_PUT
        RET
FEP_CODE_CANCEL:
        MOV BYTE PTR [FEP_CODE_N],0
        RET
FEP_CODE_ENTER:
        CMP BYTE PTR [FEP_CODE_N],5
        JNE FEP_CODE_DONE
        MOV SI,OFFSET FEP_CODE_DIGITS
        CALL FEP_CODE_DECIMAL
        CMP AL,1
        JAE FEP_SYJ11
        JMP NEAR PTR FEP_CODE_DONE
FEP_SYJ11:
        CMP AL,83
        JBE FEP_SYJ12
        JMP NEAR PTR FEP_CODE_DONE
FEP_SYJ12:
        MOV DL,AL
        ADD SI,2
        CALL FEP_CODE_DECIMAL
        CMP AL,1
        JAE FEP_SYJ13
        JMP NEAR PTR FEP_CODE_DONE
FEP_SYJ13:
        CMP AL,94
        JBE FEP_SYJ14
        JMP NEAR PTR FEP_CODE_DONE
FEP_SYJ14:
        ; DL=1-based row, AL=1-based cell. Convert to SJIS.
        MOV AH,DL
        DEC AH
        SHR AH,1
        ADD AH,81H
        CMP AH,9FH
        JBE FEP_CODE_LEAD
        ADD AH,40H
FEP_CODE_LEAD:
        TEST DL,1
        JZ FEP_CODE_EVEN
        ADD AL,3FH
        CMP AL,7FH
        JB FEP_CODE_EMIT
        INC AL
        JMP SHORT FEP_CODE_EMIT
FEP_CODE_EVEN:
        ADD AL,9EH
FEP_CODE_EMIT:
        MOV BYTE PTR [FEP_CODE_N],0
        XCHG AL,AH
        CALL FEP_PUT
        MOV AL,AH
        CALL FEP_PUT
        RET
FEP_CODE_KEY ENDP

; DS:SI points to two ASCII decimal digits.
FEP_CODE_DECIMAL PROC NEAR
        MOV AL,[SI]
        SUB AL,'0'
        MOV BL,10
        MUL BL
        ADD AL,[SI+1]
        SUB AL,'0'
        RET
FEP_CODE_DECIMAL ENDP

; ZF if vowel, preserves AL.
FEP_VOWEL PROC NEAR
        CMP AL,'a'
        JE FEP_VOWEL_END
        CMP AL,'i'
        JE FEP_VOWEL_END
        CMP AL,'u'
        JE FEP_VOWEL_END
        CMP AL,'e'
        JE FEP_VOWEL_END
        CMP AL,'o'
FEP_VOWEL_END:
        RET
FEP_VOWEL ENDP

; Find matching prefix. No matching prefix: emit first byte literally,
; shift remaining prefix left and retry. Pending buffer max 4.
FEP_MATCH PROC NEAR
FEP_RETRY:
        MOV SI,OFFSET FEP_TABLE
FEP_ROW:
        CMP BYTE PTR [SI],0
        JNE FEP_SYJ15
        JMP NEAR PTR FEP_UNKNOWN
FEP_SYJ15:
        XOR BX,BX
        XOR CX,CX
        MOV CL,[FEP_LEN]
FEP_COMPARE:
        MOV AL,[FEP_ROM+BX]
        CMP AL,[BX+SI]
        JNE FEP_ROW_NEXT
        INC BX
        LOOP FEP_COMPARE
        CMP BX,4
        JE FEP_EXACT
        CMP BYTE PTR [BX+SI],0
        JNE FEP_MATCH_DONE
FEP_EXACT:
        MOV AL,[SI+4]
        CALL FEP_KANA
        MOV AL,[SI+5]
        OR AL,AL
        JZ FEP_MATCH_CLEAR
        CALL FEP_KANA
FEP_MATCH_CLEAR:
        MOV BYTE PTR [FEP_LEN],0
FEP_MATCH_DONE:
        RET
FEP_ROW_NEXT:
        ADD SI,6
        JMP FEP_ROW
FEP_UNKNOWN:
        MOV AL,[FEP_ROM]
        CALL FEP_PUT
        DEC BYTE PTR [FEP_LEN]
        JZ FEP_MATCH_DONE
        MOV AX,WORD PTR [FEP_ROM+1]
        MOV WORD PTR [FEP_ROM],AX
        MOV AL,[FEP_ROM+3]
        MOV [FEP_ROM+2],AL
        JMP FEP_RETRY
FEP_MATCH ENDP

FEP_FLUSH_ROM PROC NEAR
        CMP BYTE PTR [FEP_LEN],0
        JNE FEP_SYJ16
        JMP NEAR PTR FEP_FLUSH_DONE
FEP_SYJ16:
        CMP BYTE PTR [FEP_LEN],1
        JNE FEP_FLUSH_RAW
        CMP BYTE PTR [FEP_ROM],'n'
        JNE FEP_FLUSH_RAW
        CALL FEP_N
        JMP SHORT FEP_FLUSH_CLEAR
FEP_FLUSH_RAW:
        XOR SI,SI
FEP_FLUSH_LOOP:
        MOV AL,[FEP_ROM+SI]
        CALL FEP_PUT
        INC SI
        XOR AX,AX
        MOV AL,[FEP_LEN]
        CMP SI,AX
        JB FEP_FLUSH_LOOP
FEP_FLUSH_CLEAR:
        MOV BYTE PTR [FEP_LEN],0
FEP_FLUSH_DONE:
        RET
FEP_FLUSH_ROM ENDP

FEP_N PROC NEAR
        MOV AL,83               ; 82 F1: n
        CALL FEP_KANA
        RET
FEP_N ENDP

; AL=1-based kana index; always stage hiragana SJIS.
FEP_KANA PROC NEAR
        PUSH AX
        MOV AH,AL
        MOV AL,82H
        CALL FEP_PUT
        MOV AL,AH
        ADD AL,9EH
        CALL FEP_PUT
        POP AX
        RET
FEP_KANA ENDP

; SI=0, CX=committed queue length. Convert only complete hiragana
; pairs; leave punctuation, ASCII and other DBCS pairs unchanged.
; Skip trail bytes of every DBCS pair even if they resemble a lead.
FEP_KATA_QUEUE PROC NEAR
        JCXZ FEP_KATA_DONE
FEP_KATA_SCAN:
        MOV AL,[FEP_QUEUE+SI]
        CMP AL,81H
        JAE FEP_SYJ17
        JMP NEAR PTR FEP_KATA_SINGLE
FEP_SYJ17:
        CMP AL,9FH
        JBE FEP_KATA_PAIR
        CMP AL,0E0H
        JAE FEP_SYJ18
        JMP NEAR PTR FEP_KATA_SINGLE
FEP_SYJ18:
        CMP AL,0EFH
        JBE FEP_SYJ19
        JMP NEAR PTR FEP_KATA_SINGLE
FEP_SYJ19:
FEP_KATA_PAIR:
        CMP CX,2
        JAE FEP_SYJ20
        JMP NEAR PTR FEP_KATA_DONE
FEP_SYJ20:
        CMP AL,82H
        JNE FEP_KATA_SKIP
        MOV AL,[FEP_QUEUE+SI+1]
        CMP AL,9FH
        JB FEP_KATA_SKIP
        CMP AL,0F1H
        JA FEP_KATA_SKIP
        SUB AL,5FH
        CMP AL,7FH
        JB FEP_KATA_STORE
        INC AL
FEP_KATA_STORE:
        MOV BYTE PTR [FEP_QUEUE+SI],83H
        MOV [FEP_QUEUE+SI+1],AL
FEP_KATA_SKIP:
        INC SI
        DEC CX
FEP_KATA_SINGLE:
        INC SI
        LOOP FEP_KATA_SCAN
FEP_KATA_DONE:
        RET
FEP_KATA_QUEUE ENDP

; Queue starts empty per input key. Maximum 8 bytes (4 prefix bytes,
; plus at most two kana); 64 bytes reserved for composition commit.
FEP_PUT PROC NEAR
        PUSH BX
        XOR BX,BX
        MOV BL,[FEP_COUNT]
        MOV [FEP_QUEUE+BX],AL
        INC BYTE PTR [FEP_COUNT]
        POP BX
        RET
FEP_PUT ENDP
