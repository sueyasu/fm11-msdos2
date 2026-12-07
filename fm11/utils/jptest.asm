; JP-3 test with standard DOS 2.x handle APIs only.
cpu 8086
bits 16
org 100h
    push cs
    pop ds
    push cs
    pop es
    mov ax,3800h
    mov dx,country
    int 21h
    jc fail
    cmp ax,81
    jne fail
    cmp word [country],2
    jne fail
    mov ah,3ch
    xor cx,cx
    mov dx,name1
    int 21h
    jc fail
    mov bx,ax
    mov ah,40h
    mov cx,payload_end-payload
    mov dx,payload
    int 21h
    jc close_fail
    cmp ax,cx
    jne close_fail
    mov ah,3eh
    int 21h
    jc fail
    mov ax,3d00h
    mov dx,name1
    int 21h
    jc fail
    mov bx,ax
    mov ah,3fh
    mov cx,payload_end-payload
    mov dx,readbuf
    int 21h
    jc close_fail
    cmp ax,cx
    jne close_fail
    mov si,payload
    mov di,readbuf
    cld
    repe cmpsb
    jne close_fail
    mov ah,3eh
    int 21h
    jc fail
    mov ah,56h
    mov dx,name1
    mov di,name2
    int 21h
    jc fail
    mov ah,41h
    mov dx,name2
    int 21h
    jc fail
    mov dx,success
    mov ah,9
    int 21h
    call ansi_test
    mov ax,4c00h
    int 21h
close_fail:
    mov ah,3eh
    int 21h
fail:
    mov dx,failure
    mov ah,9
    int 21h
    mov ax,4c01h
    int 21h
; 95 5C = JIS character whose trail is backslash; 83 61 has
; a lower-case ASCII trail which must not be uppercased.
name1 db 'JP',95h,5ch,83h,61h,'.TST',0
; E5 first byte must be stored as 05 in a directory entry.
name2 db 0e5h,40h,95h,5ch,'.TST',0
payload db 'JP-3 data',13,10
payload_end:
readbuf times payload_end-payload db 0
country times 32 db 0
success db 'JP-3 API PASS',13,10,'$'
failure db 'JP-3 API FAIL',13,10,'$'

; JP-6D: use DOS calls only, never access the FM-11 mailbox directly.
; Requires local CON stdin/stdout, no redirection, idle keyboard.
; Poll with a finite budget: a broken terminal reply cannot hang JPAPI.
ansi_test:
    xor bx,bx
    mov ax,4400h
    int 21h
    jnc .ok1
    jmp near .skip
.ok1:
    and dl,81h
    cmp dl,81h
    je .ok2
    jmp near .skip
.ok2:
    mov bx,1
    mov ax,4400h
    int 21h
    jnc .ok3
    jmp near .skip
.ok3:
    and dl,82h
    cmp dl,82h
    je .ok4
    jmp near .skip
.ok4:
    ; Flush stale input before generating reports, not afterwards.
    mov ax,0c00h
    int 21h
    ; Split CSI across three separate DOS output calls.
    mov dx,ansi_start
    mov cx,ansi_start_end-ansi_start
    call ansi_write
    jnc .ok5
    jmp near .bad
.ok5:
    mov dx,ansi_middle
    mov cx,ansi_middle_end-ansi_middle
    call ansi_write
    jnc .ok6
    jmp near .bad
.ok6:
    mov dx,ansi_finish
    mov cx,ansi_finish_end-ansi_finish
    call ansi_write
    jnc .ok7
    jmp near .bad
.ok7:
    mov si,ansi_expected
    mov cx,ansi_expected_end-ansi_expected
    call ansi_expect
    jnc .ok8
    jmp near .bad
.ok8:
    ; Position query immediately following a fullwidth character.
    mov dx,ansi_dbcs
    mov cx,ansi_dbcs_end-ansi_dbcs
    call ansi_write
    jnc .ok9
    jmp near .bad
.ok9:
    mov si,ansi_dbcs_expected
    mov cx,ansi_dbcs_expected_end-ansi_dbcs_expected
    call ansi_expect
    jnc .ok10
    jmp near .bad
.ok10:
    ; DEC save/restore includes attributes, CSI s/u saves position.
    mov dx,ansi_save
    mov cx,ansi_save_end-ansi_save
    call ansi_write
    jnc .ok11
    jmp near .bad
.ok11:
    mov si,ansi_save_expected
    mov cx,ansi_save_expected_end-ansi_save_expected
    call ansi_expect
    jnc .ok12
    jmp near .bad
.ok12:
    mov dx,ansi_pass
    jmp short .report
.skip:
    mov dx,ansi_skip
.report:
    mov ah,9
    int 21h
    ret
.bad:
    mov dx,ansi_fail
    mov ah,9
    int 21h
    mov ax,4c02h
    int 21h

ansi_write:
    mov bx,1
    mov ah,40h
    int 21h
    jc .ret
    cmp ax,cx
    je .ret
    stc
.ret:
    ret

ansi_expect:
.next:
    push cx
    mov cx,0ffffh
.poll:
    mov ah,06h
    mov dl,0ffh
    int 21h
    jnz .got
    loop .poll
    pop cx
    stc
    ret
.got:
    pop cx
    cmp al,[si]
    jne .wrong
    inc si
    loop .next
    clc
    ret
.wrong:
    stc
    ret

ansi_start db 1bh,'['
ansi_start_end:
ansi_middle db '5;'
ansi_middle_end:
ansi_finish db '12H',1bh,'[5n',1bh,'[6n'
ansi_finish_end:
ansi_expected db 1bh,'[0n',1bh,'[5;12R'
ansi_expected_end:
ansi_dbcs db 1bh,'[6;10H',95h,5ch,1bh,'[6n'
ansi_dbcs_end:
ansi_dbcs_expected db 1bh,'[6;12R'
ansi_dbcs_expected_end:
ansi_save db 1bh,'[8;9H',1bh,'7',1bh,'[31;1;7m'
          db 1bh,'[10;20H',1bh,'8',1bh,'[6n'
          db 1bh,'[s',1bh,'[12;30H',1bh,'[u',1bh,'[6n'
ansi_save_end:
ansi_save_expected db 1bh,'[8;9R',1bh,'[8;9R'
ansi_save_expected_end:
ansi_pass db 1bh,'[0m',1bh,'[?25h',13,10,'JP-6D ANSI PASS',13,10,'$'
ansi_fail db 1bh,'[0m',1bh,'[?25h',13,10,'JP-6D ANSI FAIL',13,10,'$'
ansi_skip db 'JP-6D ANSI SKIP (local CON required)',13,10,'$'
