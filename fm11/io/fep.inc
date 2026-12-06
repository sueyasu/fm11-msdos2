; Resident Japanese CON input filter, foreground only.
; All output bytes for one raw key are staged before publication.
; FEP_READ preserves BX/CX/DX/SI/DI/BP/DS/ES; AL byte, CF empty.
FEP_MODE DB 0
FEP_READING DB 0          ; uppercase-started conversion composition
FEP_LEN DB 0
FEP_ROM DB 4 DUP(0)
FEP_POS DB 0
FEP_COUNT DB 0
FEP_QUEUE DB 40 DUP(0)
FEP_COMP_LEN DB 0
FEP_COMP DB 24 DUP(0)
FEP_RAWKEY DB 0
FEP_KEY DB 0
FEP_TABLE:
        INCLUDE ROMAJI.INC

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
        CMP BYTE PTR [FEP_MODE],0
        JE FEP_IN_LOCAL3
        JMP FEP_INPUT_KANA
FEP_IN_LOCAL3:
        CALL FEP_FEED
        RET
FEP_INPUT_KANA:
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
        ; A second uppercase letter is still part of the reading
        ; until the okuri-ari stage. In candidate state it starts
        ; a new reading after accepting the current candidate.
        CMP WORD PTR [SKK_COUNT],0
        JNE FEP_4J3
        JMP NEAR PTR FEP_INPUT_TEXT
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
        JMP FEP_INPUT_DRAW
FEP_INPUT_EDIT_ROM:
        DEC BYTE PTR [FEP_LEN]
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

FEP_DISCARD PROC NEAR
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
; Maximum 24 + 8 + 1 bytes, within 40-byte queue. Copy backward.
FEP_COMMIT_PREFIX PROC NEAR
        MOV BYTE PTR [FEP_READING],0
        CALL SKK_ACCEPT
        XOR BX,BX
        MOV BL,[FEP_COMP_LEN]
        OR BX,BX
        JZ FEP_COMMIT_DONE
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
        INC BYTE PTR [FEP_MODE]
        CMP BYTE PTR [FEP_MODE],2
        JB FEP_FEED_DONE
        MOV BYTE PTR [FEP_MODE],0
FEP_FEED_DONE:
        RET
FEP_NOT_SWITCH:
        CMP BYTE PTR [FEP_MODE],0
        JNE FEP_MODE_ON
        JMP FEP_LITERAL
FEP_MODE_ON:
        CMP AL,'l'
        JNE FEP_FEED_NOT_L
        CALL FEP_FLUSH_ROM
        MOV BYTE PTR [FEP_MODE],0
        RET
FEP_FEED_NOT_L:
        CMP AL,3                ; Ctrl-C cancels pending input
        JE FEP_CANCEL
        CMP AL,18H              ; Ctrl-X
        JE FEP_CANCEL
        CMP AL,8
        JE FEP_BACK
        CMP AL,7FH
        JE FEP_BACK
        CMP AL,27H              ; n' explicitly commits n
        JNE FEP_LETTER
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
        JNE FEP_APPEND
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
        JE FEP_UNKNOWN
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
        JE FEP_FLUSH_DONE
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
        JB FEP_KATA_SINGLE
        CMP AL,9FH
        JBE FEP_KATA_PAIR
        CMP AL,0E0H
        JB FEP_KATA_SINGLE
        CMP AL,0EFH
        JA FEP_KATA_SINGLE
FEP_KATA_PAIR:
        CMP CX,2
        JB FEP_KATA_DONE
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
; plus at most two kana); 40 bytes reserved for composition commit.
FEP_PUT PROC NEAR
        PUSH BX
        XOR BX,BX
        MOV BL,[FEP_COUNT]
        MOV [FEP_QUEUE+BX],AL
        INC BYTE PTR [FEP_COUNT]
        POP BX
        RET
FEP_PUT ENDP
