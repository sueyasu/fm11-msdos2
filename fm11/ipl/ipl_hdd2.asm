; MBR second stage, 0120:0000. MBR remains at 0100:0000.
cpu 8086
bits 16
org 0
    jmp short boot
    db 'H2IPL1'
boot:
    push cs
    pop ds
    mov ax,0100h
    mov es,ax
    mov di,446
    xor bp,bp
    ; MBR loads a fresh second stage; active is initialized to FFh in its image.
.scan:
    cmp byte [es:di],80h
    jne .next
    cmp byte [active],0ffh
    jne halt
    cmp byte [es:di+4],1
    jne halt
    cmp word [es:di+14],0
    jne halt
    cmp word [es:di+12],113
    jb halt
    cmp word [es:di+12],32768
    ja halt
    mov ax,[es:di+8]
    mov dx,[es:di+10]
    mov cx,ax
    or cx,dx
    jz halt
    shl ax,1
    rcl dx,1
    jc halt
    mov [start_lba],ax
    mov [disk_lba_hi],dx
    mov ax,bp
    mov [active],al
.next:
    add di,16
    inc bp
    cmp bp,4
    jb .scan
    cmp byte [active],0ffh
    je halt
    ; Read VBR into scratch; native bootable marker and BPB checked.
    mov ax,[start_lba]
    mov bx,3000h
    mov cl,46h
    call hdd_sector
    jc halt
    inc ax
    jnz .vbr2
    inc word [disk_lba_hi]
.vbr2:
    inc bh                   ; BX += 256, BL unchanged
    call hdd_sector
    jc halt
    xor bx,bx
    mov es,bx
    cmp word [es:3003h],4d46h
    jne halt
    cmp word [es:3005h],3131h
    jne halt
    cmp word [es:3007h],3248h
    jne halt
    cmp word [es:3009h],2050h
    jne halt
    cmp word [es:300bh],512
    jne halt
    cmp word [es:300eh],73
    jne halt
    cmp word [es:31feh],0aa55h
    jne halt
    ; VBR+1..72 logical sectors, fixed IO.SYS/MSDOS.SYS layout.
    inc ax
    jnz .start
    inc word [disk_lba_hi]
.start:
    mov bx,4000h
.load:
    call hdd_sector
    jc halt
    inc ax
    jnz .advance
    inc word [disk_lba_hi]
.advance:
    inc bh                   ; BX += 256, BL unchanged
    cmp bx,0d000h
    jb .load
    ; AL=2 identifies HDD, AH=80h|slot identifies partition boot.
    mov ah,[active]
    or ah,80h
    mov al,2
    jmp 0400h:0
halt:
    cli
.wait:
    hlt
    jmp .wait
active db 0ffh
start_lba dw 0
disk_lba_hi dw 0
; MBR has already established binary mode; omit unused initialization/SENSE.
%define MDC_STAGE2 1
%define MDC_LBA32 1
%include "fm11/io/mdc.inc"
; PTM timer 3: 19200 Hz / 8, 15 s, continuous, no IRQ.
; Explicitly acknowledge stale timeout. Preserve registers; pending returns ZF=1.
disk_timer_start:
    push ax
    push dx
    pushf
    ; MBR enters with IF clear; no interrupt can interleave the PTM access.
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
dw 0aa55h
