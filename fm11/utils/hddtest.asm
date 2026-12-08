; HDD-1 read-only raw transport regression. Never calls raw write.
cpu 8086
bits 16
org 100h
start:
    push cs
    pop ds
    mov ax,0760h
    mov es,ax
    cmp word [es:55h],4448h
    je .sig2
    jmp fail
.sig2:
    cmp word [es:57h],3144h
    je .query
    jmp fail
.query:
    push cs
    pop es
    mov byte [stage],1
    call 0760h:0051h
    jnc .got
    jmp fail
.got:
    mov [model],al
    mov [capacity],bx
    mov [capacity+2],dx
    mov dx,msg_model
    call print
    xor ax,ax
    mov al,[model]
    call hexword
    mov dx,msg_capacity
    call print
    mov ax,[capacity+2]
    call hexword
    mov ax,[capacity]
    call hexword
    call newline
    ; Validate reported capacity against the known model geometry.
    mov si,models
.scan:
    mov al,[si]
    or al,al
    jnz .not_end
    jmp fail
.not_end:
    cmp al,[model]
    je .found
    add si,5
    jmp short .scan
.found:
    mov ax,[si+1]
    cmp ax,[capacity]
    je .high
    jmp fail
.high:
    mov ax,[si+3]
    cmp ax,[capacity+2]
    je .first
    jmp fail
.first:
    mov byte [stage],2
    xor ax,ax
    xor si,si
    mov cx,8
    call checked_read
    ; Last complete 4 KiB run.
    mov byte [stage],3
    mov ax,[capacity]
    mov si,[capacity+2]
    sub ax,16
    sbb si,0
    mov cx,8
    call checked_read
    ; Last complete 512-byte block.
    mov byte [stage],4
    mov ax,[capacity]
    mov si,[capacity+2]
    sub ax,2
    sbb si,0
    mov cx,1
    call checked_read
    ; Test a transfer crossing 0xFFFF -> 0x10000 physical records.
    cmp word [capacity+2],0
    je .bounds
    mov byte [stage],5
    mov ax,0fffch
    xor si,si
    mov cx,4
    call checked_read
    mov ax,0
    mov si,1
    mov cx,1
    call checked_read
.bounds:
    mov byte [stage],6
    mov ax,[capacity]
    mov si,[capacity+2]
    sub ax,1
    sbb si,0
    mov cx,1
    call rejected
    mov ax,[capacity]
    mov si,[capacity+2]
    mov cx,1
    call rejected
    mov ax,0ffffh
    mov si,ax
    mov cx,1
    call rejected
    xor ax,ax
    xor si,si
    xor cx,cx
    call rejected
    mov cx,9
    call rejected
    ; Valid I/O must still work after invalid requests.
    mov byte [stage],7
    xor ax,ax
    xor si,si
    mov cx,1
    call checked_read
    mov dx,passmsg
    call print
    mov ax,4c00h
    int 21h

; Repeat the read into two differently initialized buffers, compare all
; returned bytes and check both trailing sentinels.
checked_read:
    push ax
    push si
    push cx
    push cs
    pop es
    push ax
    push cx
    mov di,buf1
    mov ax,0a5a5h
    mov cx,2049
    cld
    rep stosw
    mov di,buf2
    mov ax,05a5ah
    mov cx,2049
    rep stosw
    pop cx
    pop ax
    mov di,buf1
    call 0760h:0049h
    jnc .second
    jmp fail
.second:
    mov di,buf2
    call 0760h:0049h
    jnc .compare
    jmp fail
.compare:
    mov bx,cx
    mov cl,8
    shl bx,cl
    mov cx,bx
    mov si,buf1
    mov di,buf2
    repe cmpsw
    je .guard
    jmp fail
.guard:
    cmp word [si],0a5a5h
    je .guard2
    jmp fail
.guard2:
    cmp word [es:di],05a5ah
    je .ok
    jmp fail
.ok:
    pop cx
    pop si
    pop ax
    ret
rejected:
    push cs
    pop es
    mov di,buf1
    mov word [buf1],0a55ah
    call 0760h:0049h
    jc .guard
    jmp fail
.guard:
    cmp word [buf1],0a55ah
    je .ok
    jmp fail
.ok:
    ret
print:
    push ax
    mov ah,9
    int 21h
    pop ax
    ret
newline:
    mov dx,crlf
    jmp print
hexword:
    push ax
    push bx
    push cx
    push dx
    mov bx,ax
    mov cx,4
.digit:
    rol bx,1
    rol bx,1
    rol bx,1
    rol bx,1
    mov dl,bl
    and dl,15
    add dl,'0'
    cmp dl,'9'
    jbe .emit
    add dl,7
.emit:
    mov ah,2
    int 21h
    loop .digit
    pop dx
    pop cx
    pop bx
    pop ax
    ret
fail:
    mov dx,failmsg
    call print
    xor ax,ax
    mov al,[stage]
    call hexword
    call newline
    mov ax,4c01h
    int 21h
msg_model db 'MDC model: $'
msg_capacity db '  physical records: $'
crlf db 13,10,'$'
passmsg db 'HDD-1 RAW READ PASS',13,10,'$'
failmsg db 'HDD-1 RAW READ FAIL stage $'
stage db 0
model db 0
capacity dd 0
models:
    db 4
    dd 157*4*32
    db 5
    dd 157*6*32
    db 8
    dd 315*2*32
    db 9
    dd 315*4*32
    db 10
    dd 315*6*32
    db 12
    dd 315*8*32
    db 20
    dd 747*4*32
    db 21
    dd 747*7*32
    db 22
    dd 747*11*32
    db 0
buf1 times 4098 db 0
buf2 times 4098 db 0
