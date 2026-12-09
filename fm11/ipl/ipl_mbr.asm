; FM-11 partitioned HDD bootstrap. ROM loads this 512-byte MBR.
; Load fixed second-stage sector (logical LBA 1) into 0000:1200.
cpu 8086
bits 16
org 0
    jmp short relocate
    db 90h
    db 'FM11MBR '
relocate:
    cli
    xor ax,ax
    mov ss,ax
    mov sp,3f00h
    push cs
    pop ds
    mov ax,0100h
    mov es,ax
    xor si,si
    xor di,di
    mov cx,256
    cld
    rep movsw
    jmp 0100h:boot
boot:
    push cs
    pop ds
    call hdd_set_binary
    jc halt
    mov ax,2
    mov bx,1200h
    mov cl,46h
    call hdd_sector
    jc halt
    inc ax
    add bx,256
    call hdd_sector
    jc halt
    mov ax,0120h
    mov es,ax
    cmp word [es:0],06ebh
    jne halt
    cmp word [es:2],3248h
    jne halt
    cmp word [es:4],5049h
    jne halt
    cmp word [es:6],314ch
    jne halt
    cmp word [es:510],0aa55h
    jne halt
    jmp 0120h:0
halt:
    cli
.wait:
    hlt
    jmp .wait
%include "fm11/io/mdc.inc"
times 446-($-$$) db 0
times 64 db 0
dw 0aa55h
