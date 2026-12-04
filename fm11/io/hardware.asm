cpu 8086
bits 16
org 0
; Far-call entry table at 0500:0000.
call near disk_read
retf
call near disk_write
retf
call near local_out
retf
call near local_in
retf
call near serial_out
retf
call near serial_in
retf
; Calling convention disk: AX=physical LBA, ES:DI=256-byte buffer.
; Local and serial: AL character, input returns CF=1 if no character.
disk_read:
    mov byte [cs:mode],0x44
    jmp short disk_io
disk_write:
    mov byte [cs:mode],0x48
disk_io:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push ds
    push es
    push cs
    pop ds
    mov bx,ax
    mov [user_off],di
    mov [user_seg],es
    cmp ax,1280
    jae .bad
    mov cl,5
    shr ax,cl
    mov [cyl],al
    mov ax,bx
    and ax,31
    mov cl,al
    and al,15
    inc al
    mov [sector],al
    mov al,cl
    and al,16
    mov cl,4
    shr al,cl
    mov [head],al
    ; Fixed DMA bounce at physical 02000h, below IO.SYS load address.
    cmp byte [mode],0x48
    jne .start
    mov ax,[user_seg]
    mov ds,ax
    mov si,[cs:user_off]
    xor ax,ax
    mov es,ax
    mov di,0x2000
    mov cx,128
    cld
    rep movsw
    push cs
    pop ds
.start:
    mov byte [attempts],3
.retry:
    call transfer
    jnc .ok
    mov byte [pos],0xff
    dec byte [attempts]
    jnz .retry
.bad:
    stc
    jmp short .done
.ok:
    cmp byte [mode],0x44
    jne .good
    xor ax,ax
    mov ds,ax
    mov si,0x2000
    mov es,[cs:user_seg]
    mov di,[cs:user_off]
    mov cx,128
    cld
    rep movsw
.good:
    clc
.done:
    pop es
    pop ds
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret
transfer:
    mov dx,0x1a
    mov al,4
    out dx,al
    mov dx,0xfd1d
    xor al,al
    out dx,al
    mov dx,0xfd18
    call idle
    jc .fail
    cmp byte [pos],0xff
    jne .known
    mov al,0x0b
    call type1
    jc .fail
    mov byte [pos],0
.known:
    mov al,[pos]
    inc dx
    out dx,al
    dec dx
    cmp al,[cyl]
    je .positioned
    add dx,3
    mov al,[cyl]
    out dx,al
    sub dx,3
    mov al,0x1b
    call type1
    jc .fail
    mov al,[cyl]
    mov [pos],al
.positioned:
    xor al,al
    out 0x1c,al
    out 0x10,al
    mov al,0x20
    out 0x10,al
    mov al,0xff
    out 0x11,al
    xor al,al
    out 0x11,al
    out 0x20,al
    mov al,[mode]
    out 0x1b,al
    in al,0x18
    mov dx,0xfd1a
    mov al,[sector]
    out dx,al
    mov dx,0xfd1c
    mov al,[head]
    out dx,al
    xor al,al
    out 0x1a,al
    mov dx,0xfd18
    mov al,0x80
    cmp byte [mode],0x44
    je .issue
    mov al,0xa0
.issue:
    out dx,al
    mov bx,8
.poll_again:
    mov cx,0xffff
.poll:
    in al,dx
    test al,0x10
    jnz .abort
    test al,3
    jz .complete
    loop .poll
    dec bx
    jnz .poll_again
.abort:
    mov al,0xd0
    out dx,al
    jmp short .fail
.complete:
    or al,al
    jnz .fail
    in al,0x18
    test al,1
    jz .fail
    clc
    jmp short .mask
.fail:
    stc
.mask:
    pushf
    mov al,4
    out 0x1a,al
    popf
    ret
type1:
    out dx,al
    mov cx,16
.delay:
    loop .delay
    call idle
    jc .done
    test al,0x90
    jz .done
    stc
.done:
    ret
idle:
    mov bx,64
.again:
    mov cx,0xffff
.poll:
    in al,dx
    test al,1
    jz .done
    loop .poll
    dec bx
    jnz .again
    stc
.done:
    ret
mode db 0
pos db 0xff
cyl db 0
head db 0
sector db 0
attempts db 0
user_off dw 0
user_seg dw 0
local_out:
    push ax
    mov ah,al
    mov al,0x12
    call local_subcall
    pop ax
    ret
local_in:
    xor ah,ah
    mov al,0x2d
    call local_subcall
    jc .none
    test ah,ah
    jnz .none
    test al,al
    jz .none
    clc
    ret
.none:
    stc
    ret
serial_out:
    push ax
    push cx
    push dx
    mov ah,al
    mov dx,0xfd07
    mov cx,0xffff
.wait:
    in al,dx
    test al,1
    jnz .ready
    loop .wait
    stc
    jmp short .done
.ready:
    dec dx
    mov al,ah
    out dx,al
    clc
.done:
    pop dx
    pop cx
    pop ax
    ret
serial_in:
    push dx
    mov dx,0xfd07
    in al,dx
    test al,2
    jz .none
    dec dx
    in al,dx
    clc
    pop dx
    ret
.none:
    stc
    pop dx
    ret
SUB_CPU_CTRL equ 0xFD05
SUB_MAILBOX  equ 0xFC80
SUB_CHAROUT  equ 0x12
SUB_STRINGOUT equ 0x03
SUB_INKEY2   equ 0x2D

; AL=command, AH=parameter. On success CF=0, AH=status/result FC83,
; AL=data/result FC84. On failure CF=1.
; Never touches DS/ES/SS, SI/DI/BP or the caller's other registers.
local_subcall:
    push bx
    push cx
    push dx
    mov bx,ax
    mov dx,SUB_CPU_CTRL
    mov cx,0xffff
.wait_ready:
    in al,dx
    test al,0x80
    jz .halt
    loop .wait_ready
    jmp .failed
.halt:
    mov al,0x80
    out dx,al
    mov cx,0xffff
.wait_halt:
    in al,dx
    test al,0x80
    jnz .install
    loop .wait_halt
    xor al,al
    out dx,al
    jmp .failed
.install:
    mov dx,SUB_MAILBOX
    xor al,al
    out dx,al
    inc dx
    out dx,al
    inc dx
    mov al,bl
    out dx,al
    inc dx
    mov al,bh
    out dx,al
    inc dx
    cmp bl,0x20
    je .rect
    cmp bl,SUB_STRINGOUT
    jne .single
    push si
    xor cx,cx
    mov cl,bh
    jcxz .filled
    or si,si
    jz .spaces
.copy:
    mov al,[si]
    inc si
    out dx,al
    inc dx
    loop .copy
    jmp short .filled
.spaces:
    mov al,' '
.fill:
    out dx,al
    inc dx
    loop .fill
.filled:
    pop si
    jmp short .release
.rect:
    dec dx
    push si
    mov cx,11
    jmp .copy
.single:
    xor al,al
    out dx,al
.release:
    xor al,al
    mov dx,SUB_CPU_CTRL
    out dx,al
    mov cx,0xffff
.wait_complete:
    in al,dx
    test al,0x80
    jz .completed
    loop .wait_complete
    jmp .failed
.completed:
    mov dx,SUB_MAILBOX+3
    in al,dx
    mov ah,al
    inc dx
    in al,dx
    clc
    jmp short .return
.failed:
    stc
.return:
    pop dx
    pop cx
    pop bx
    ret

