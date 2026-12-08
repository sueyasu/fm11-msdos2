; HDD-1 raw transport regression. Default read-only; /RW requires fixture.
cpu 8086
bits 16
org 100h
start:
    push cs
    pop ds
    ; Exact optional /RW switch, otherwise remain read-only.
    mov si,81h
.skip:
    lodsb
    cmp al,' '
    je .skip
    cmp al,13
    je .args_ok
    cmp al,'/'
    jne .args_bad
    lodsb
    and al,0dfh
    cmp al,'R'
    jne .args_bad
    lodsb
    and al,0dfh
    cmp al,'W'
    jne .args_bad
.tail:
    lodsb
    cmp al,' '
    je .tail
    cmp al,13
    jne .args_bad
    mov byte [rw],1
    jmp short .args_ok
.args_bad:
    mov dx,usage
    call print
    mov ax,4c02h
    int 21h
.args_ok:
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
    cmp byte [rw],0
    je .exit
    call fixture_test
.exit:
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

; Fixture record: 64 repetitions of little-endian LBA low word/high word.
; Write pattern: bitwise complement of each word. Record zero never written.
; Validate every selected range before any write; record zero is a fixture marker.
fixture_test:
    mov byte [stage],8
    xor ax,ax
    xor si,si
    mov cx,1
    call pattern_read
    mov byte [stage],9
    ; Read all targets and adjacent guard records before any writes.
    mov byte [writing],0
    call target_pass
    mov dx,confirm
    call print
    mov ah,1
    int 21h
    and al,0dfh
    cmp al,'Y'
    je .confirmed
    mov dx,cancelmsg
    call print
    mov ax,4c02h
    int 21h
.confirmed:
    call newline
    mov byte [stage],10
    mov byte [writing],1
    call target_pass
    mov dx,rwpass
    call print
    ret

; 1-block low LBA, 8-block last run, 4-block cross-boundary and
; 1-block high LBA. Targets deliberately disjoint.
target_pass:
    mov ax,2
    xor si,si
    mov cx,1
    call target
    mov ax,[capacity]
    mov si,[capacity+2]
    sub ax,16
    sbb si,0
    mov cx,8
    call target
    cmp word [capacity+2],0
    je .done
    mov ax,0fffch
    xor si,si
    mov cx,4
    call target
    mov ax,8
    mov si,1
    mov cx,1
    call target
.done:
    ret

target:
    push ax
    push si
    push cx
    cmp byte [writing],0
    jne .write
    call pattern_read
    jmp short .done
.write:
    ; Revalidate current target just before writing.
    call pattern_read
    push ax
    push si
    push cx
    mov byte [invert],1
    call make_pattern
    pop cx
    pop si
    pop ax
    mov di,buf2
    call 0760h:004Dh
    jnc .readback
    jmp fail
.readback:
    call compare_pattern
    mov byte [invert],0
.done:
    pop cx
    pop si
    pop ax
    ret

pattern_read:
    mov byte [invert],0
    ; For record zero a separate signature replaces the first 16 bytes.
compare_pattern:
    push ax
    push si
    push cx
    call make_pattern
    pop cx
    pop si
    pop ax
    push ax
    push si
    push cx
    mov di,buf1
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
    cld
    repe cmpsw
    je .ok
    jmp fail
.ok:
    pop cx
    pop si
    pop ax
    ret

; SI:AX = first 256-byte LBA; CX = number of 512-byte blocks.
; Produce expected bytes in buf2 without relying on data from the device.
make_pattern:
    push cs
    pop es
    mov di,buf2
    mov dx,si
    mov bx,ax
    mov bp,cx
    shl bp,1
    cld
.record:
    mov cx,64
.pair:
    mov ax,bx
    cmp byte [invert],0
    je .low
    not ax
.low:
    stosw
    mov ax,dx
    cmp byte [invert],0
    je .high
    not ax
.high:
    stosw
    loop .pair
    add bx,1
    adc dx,0
    dec bp
    jnz .record
    ; Detect first LBA zero from original record count and final LBA.
    or dx,dx
    jnz .done
    cmp bx,2
    jne .done
    cmp byte [invert],0
    jne .done
    mov si,magic
    mov di,buf2
    mov cx,16
    rep movsb
.done:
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
usage db 'Usage: HDDTEST [/RW]',13,10,'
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

confirm db 'Dedicated test image only. Overwrite test sectors (Y/N)? 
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

cancelmsg db 13,10,'Cancelled.',13,10,'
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

rwpass db 'HDD-1 PATTERN READ/WRITE PASS',13,10,'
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

magic db 'FM11-HDD1-TEST!!'
rw db 0
writing db 0
invert db 0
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
