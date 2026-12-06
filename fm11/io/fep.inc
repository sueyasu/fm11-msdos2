; Resident Japanese CON input filter, foreground only.
; All output bytes for one raw key are staged before publication.
; FEP_READ preserves BX/CX/DX/SI/DI/BP/DS/ES; AL byte, CF empty.
FEP_MODE DB 0
FEP_LEN DB 0
FEP_ROM DB 4 DUP(0)
FEP_POS DB 0
FEP_COUNT DB 0
FEP_QUEUE DB 12 DUP(0)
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
        PUSH AX
        CALL FEP_HIDE
        POP AX
        CALL FEP_FEED
        JMP FEP_NEXT
FEP_POP:
        XOR BX,BX
        MOV BL,[FEP_POS]
        MOV AL,[FEP_QUEUE+BX]
        INC BYTE PTR [FEP_POS]
        CLC
        JMP SHORT FEP_RETURN
FEP_EMPTY:
        CALL FEP_SHOW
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
        CMP BYTE PTR [FEP_MODE],3
        JB FEP_FEED_DONE
        MOV BYTE PTR [FEP_MODE],0
FEP_FEED_DONE:
        CALL FEP_STATUS_DRAW
        RET
FEP_NOT_SWITCH:
        CMP BYTE PTR [FEP_MODE],0
        JNE FEP_MODE_ON
        JMP FEP_LITERAL
FEP_MODE_ON:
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

; AL=1-based kana index, convert to hiragana or katakana SJIS.
; 83 40..96 skips 7F. Both bytes staged before next peek.
FEP_KANA PROC NEAR
        PUSH AX
        MOV AH,AL
        CMP BYTE PTR [FEP_MODE],2
        JE FEP_KATA
        MOV AL,82H
        CALL FEP_PUT
        MOV AL,AH
        ADD AL,9EH
        JMP SHORT FEP_KANA_TAIL
FEP_KATA:
        MOV AL,83H
        CALL FEP_PUT
        MOV AL,AH
        ADD AL,3FH
        CMP AL,7FH
        JB FEP_KANA_TAIL
        INC AL
FEP_KANA_TAIL:
        CALL FEP_PUT
        POP AX
        RET
FEP_KANA ENDP

; Queue starts empty per input key. Maximum 8 bytes (4 prefix bytes,
; plus at most two kana); 12 bytes reserved. No other producer.
FEP_PUT PROC NEAR
        PUSH BX
        XOR BX,BX
        MOV BL,[FEP_COUNT]
        MOV [FEP_QUEUE+BX],AL
        INC BYTE PTR [FEP_COUNT]
        POP BX
        RET
FEP_PUT ENDP
