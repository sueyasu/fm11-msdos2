; FM-11 whole-disk HDD IPL; standard ROM loads LBA0..1 at 07C0:0000.
cpu 8086
bits 16
org 0
    jmp short relocate
    db 0x90
    db 'FM11DOS '
    dw 512
    db 8
    dw 73
    db 2
    dw 128,20160
    db 0xf8
    dw 12
    dw 16,4
    dw 0
relocate:
    cli
    xor ax,ax
    mov ss,ax
    mov sp,0x3f00
    ; Release PTM reset, select CR3, external clock /8, no IRQ.
    mov dx,0xfd39
    mov al,1
    out dx,al
    dec dx
    mov al,0x80
    out dx,al
    inc dx
    xor al,al
    out dx,al
    dec dx
    inc ax
    out dx,al
    push cs
    pop ds
    mov ax,0x0100
    mov es,ax
    xor si,si
    xor di,di
    mov cx,256
    cld
    rep movsw
    jmp 0x0100:boot
boot:
    push cs
    pop ds
    call hdd_check_model
    jc halt
    call hdd_set_binary
    jc halt
    mov ax,2
    mov bx,0x4000
    mov cl,0x46
.load:
    call hdd_sector
    jc halt
    inc ax
    add bx,256
    cmp bx,0xD000
    jb .load
    mov ax,2
    jmp 0x0400:0
halt:
    cli
.wait:
    hlt
    jmp .wait
%include "fm11/io/mdc.inc"
; PTM timer 3: 19200 Hz / 8, 15 s, continuous, no IRQ.
; Explicitly acknowledge stale timeout. Preserve registers; pending returns ZF=1.
disk_timer_start:
    push ax
    push dx
    pushf
    cli
    mov dx,0xfd3e
    mov ax,0x9f8c
    out dx,al
    inc dx
    mov al,ah
    out dx,al
    mov dl,0x39             ; acknowledge any stale T3 timeout
    in al,dx
    mov dl,0x3e             ; status then counter MSB clears flag
    in al,dx
    popf
    pop dx
    pop ax
    ret
disk_timer_pending:
    push ax
    push dx
    mov dx,0xfd39
    in al,dx
    test al,4
    pop dx
    pop ax
    ret

times 510-($-$$) db 0
dw 0xaa55
