; FM-11 8088 floppy IPL (2D or 2HD), boot ROM entry 07C0:0000.
; Adapted from fm11-cpm86 (MIT). Load 36 KiB reserved system area.
; Relocate to 0100:0000; stack below load area.
cpu 8086
bits 16
org 0

SER_STATUS equ 0xFD07
%ifdef MEDIA_2HD
BOOT_MEDIA equ 1
TOTAL_SECTORS equ 2464
FAT_SECTORS equ 4
SIDE_SECTORS equ 8
PHYS_BYTES equ 1024
LOGICAL_SPT equ 16
CLUSTER_SECTORS equ 2
RESERVED_SECTORS equ 74
FIRST_SECTOR equ 2
DMA_ADDR equ 0x12
DMA_COUNT equ 0x13
DMA_BANK equ 0x21
FDC_CMD equ 0xFD30
%else
BOOT_MEDIA equ 0
TOTAL_SECTORS equ 640
FAT_SECTORS equ 2
SIDE_SECTORS equ 16
PHYS_BYTES equ 256
LOGICAL_SPT equ 8
CLUSTER_SECTORS equ 1
RESERVED_SECTORS equ 73
FIRST_SECTOR equ 3
DMA_ADDR equ 0x10
DMA_COUNT equ 0x11
DMA_BANK equ 0x20
FDC_CMD equ 0xFD18
%endif
DMA_TC equ 0x18
DMA_MASK equ 0x1A
DMA_MODE equ 0x1B
DMA_FF equ 0x1C
FDC_TRACK equ FDC_CMD+1
FDC_SIDE equ FDC_CMD+4

start:
    jmp short relocate
    db 0x90
    db 'FM11DOS '
    dw 512
    db CLUSTER_SECTORS
    dw RESERVED_SECTORS
    db 2
    dw 64
    dw TOTAL_SECTORS
    db 0xf9
    dw FAT_SECTORS
    dw LOGICAL_SPT,2
    dw 0

relocate:
    cli
    xor ax,ax
    mov ss,ax
    mov sp,0x3f00             ; private IPL stack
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
    mov dx,SER_STATUS
    ; The original FM-11 boot ROM can leave USART0 initialized with
    ; DTR asserted and a named-pipe terminal connected. Resetting its
    ; 8251 then drives DTR low and CNamedPipe::DoClose() disconnects it.
    ; Reuse an already-enabled transmitter without touching command port.
    in al,dx
    test al,1                  ; TxRDY
    jnz .serial_ready
    ; On a cold, disabled USART use the proven 8251 reset sequence.
    ; No active transmitter is available in that case.
    xor al,al
    out dx,al
    out dx,al
    out dx,al
    mov al,0x40
    out dx,al
    mov al,0x4E
    out dx,al
    mov al,0x37               ; DTR and TxEN asserted
    out dx,al
.serial_ready:
    mov ax,0x0100
    mov es,ax
    xor si,si
    xor di,di
    mov cx,256
    cld
    rep movsw
    jmp 0x0100:boot

boot:
    xor ax,ax
    mov ds,ax
    mov dx,0xfd23
    in al,dx
    not al
    and al,3
    mov [cs:boot_unit],al
    mov bx,0x4000             ; 8237 CH0 physical DMA destination
    xor bp,bp                 ; cylinder
    xor di,di                 ; both formats start at C0/H0
    mov si,FIRST_SECTOR       ; skip full IPL physical sector(s)
.loop:
    call read_sector
    jc halt
    add bx,PHYS_BYTES
    cmp bx,0xD000
    je loaded
    inc si
    cmp si,SIDE_SECTORS+1
    jb .loop
    mov si,1
    inc di
    cmp di,2
    jb .loop
    xor di,di
    inc bp
    jmp .loop

loaded:
    mov al,BOOT_MEDIA
    mov ah,[cs:boot_unit]
    jmp 0x0400:0x0000

halt:
    cli
.again:
    hlt
    jmp .again

; BX=DMA destination (bank 0); BP=cylinder; DI=head; SI=sector.
; Preserves BX/BP/DI/SI, clobbers AX/CX/DX.
; Return CF=0 only when FDC succeeded and DMA terminal count asserted.
read_sector:
    mov dx,DMA_MASK
    mov al,4+BOOT_MEDIA
    out dx,al
    call position_head
    jnc .positioned
    ret                       ; DMA remains masked on positioning error
.positioned:
    mov dx,DMA_FF
    xor al,al
    out dx,al
    mov dx,DMA_ADDR
    mov ax,bx
    out dx,al
    mov al,ah
    out dx,al
    mov dx,DMA_COUNT
    mov ax,PHYS_BYTES-1
    out dx,al
    mov al,ah
    out dx,al
    xor al,al
    mov dx,DMA_BANK
    out dx,al
    mov dx,DMA_MODE
    mov al,0x44+BOOT_MEDIA
    out dx,al
    mov dx,DMA_TC
    in al,dx
    mov dx,FDC_TRACK+1        ; sector register
    mov ax,si
    out dx,al                 ; sector
    mov dx,FDC_SIDE
    mov ax,di
%ifdef MEDIA_2HD
    or al,0x40                ; all 2HD tracks MFM
%endif
    out dx,al                 ; head / density
    mov dx,DMA_MASK
    mov al,BOOT_MEDIA
    out dx,al                 ; unmask DMA channel
    mov dx,FDC_CMD
    mov al,0x80
    out dx,al                 ; FDC READ
    call disk_timer_start
.poll:
    in al,dx
    test al,0x10
    jnz .poll_bad
    test al,3                 ; BUSY or DRQ
    jz .poll_complete
    call disk_timer_pending
    jz .poll
.poll_bad:
    mov al,0xd0
    out dx,al
    jmp .bad
.poll_complete:
.complete:
    or al,al
    jnz .bad
    mov dx,DMA_TC
    in al,dx
    test al,1<<BOOT_MEDIA
    jz .bad
    clc
    jmp .finish
.bad:
    stc
.finish:
    pushf
    mov dx,DMA_MASK
    mov al,4+BOOT_MEDIA
    out dx,al
    popf
    ret

; The ROM loads the 2D IPL or the first 1024-byte MFM sector.
position_head:
    ; Select the same DIP unit for every transfer.
    mov dx,FDC_SIDE+1
    mov al,[cs:boot_unit]
%ifndef MEDIA_2HD
    or al,0x80                ; Mini-FDC motor on
%endif
    out dx,al
    mov dx,FDC_CMD
    call wait_type1_idle
    jc .done
    cmp byte [cs:physical_cyl],0xff
    jne .known
    mov al,0x0b               ; RESTORE without verify
    call type1
    jc .done
    mov byte [cs:physical_cyl],0
.known:
    mov ax,bp
    cmp al,[cs:physical_cyl]
    je .ok
    mov dx,FDC_TRACK+2        ; DATA = destination cylinder
    out dx,al
    mov dx,FDC_CMD
    mov al,0x1b               ; SEEK without verify
    call type1
    jc .done
    mov ax,bp
    mov [cs:physical_cyl],al
.ok:
    clc
.done:
    ret

type1:
    out dx,al
    mov cx,16
.delay:
    loop .delay
    call wait_type1_idle
    jc .done
    test al,0x90              ; not ready / seek error
    jz .done
    stc
.done:
    ret

wait_type1_idle:
    call disk_timer_start
.poll:
    in al,dx
    test al,1                 ; Type I bit 1 is INDEX, not DRQ
    jz .done
    call disk_timer_pending
    jz .poll
    stc
.done:
    ret

physical_cyl db 0xff
boot_unit db 0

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

