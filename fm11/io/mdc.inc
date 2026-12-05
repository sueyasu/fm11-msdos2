; FM-11 MDC single-sector transport (M2233B, 256-byte physical sectors).
; AX = physical LBA, BX = DMA bank-0 address, CL = DMA mode 46h/4Ah.
; All general registers preserved by hdd_sector. CF set on failure.
; Based on the FM-11 CP/M-86 MDC protocol (MIT), independently structured.
hdd_set_binary:
    mov dx,0xfdc2
    mov al,0x20
    out dx,al
    mov dx,0xfdc0
    mov al,0x11
    out dx,al
    inc dx
    mov al,0x70
    out dx,al
    xor al,al
    out dx,al
    jmp hdd_wait

; SENSE result byte 4 is model 09h for M2233B.
hdd_check_model:
    mov dx,0xfdc2
    mov al,0x20
    out dx,al
    mov dx,0xfdc0
    mov al,0x14
    out dx,al
    inc dx
    xor al,al
    out dx,al
    out dx,al
    call hdd_wait
    jc .done
    cmp byte [cs:hdd_model],9
    je .done
    stc
.done:
    ret

hdd_sector:
%ifdef MDC_RUN
    push dx
    mov dx,0xff
    call hdd_run
    pop dx
    ret
; DX = DMA byte count minus one, bank 0, length up to 4096.
hdd_run:
%endif
    push ax
    push bx
    push cx
    push dx
    push si
    push di
%ifdef MDC_RUN
    push bp
%endif
    mov si,ax
    mov di,cx
%ifdef MDC_RUN
    mov bp,dx
%endif
    mov al,6
    out 0x1a,al
    xor al,al
    out 0x1c,al
    mov ax,bx
    out 0x14,al
    mov al,ah
    out 0x14,al
%ifdef MDC_RUN
    mov ax,bp
    out 0x15,al
    mov al,ah
    out 0x15,al
    xor al,al
%else
    mov al,0xff
    out 0x15,al
    xor al,al
    out 0x15,al
%endif
    out 0x22,al
    mov ax,di
    out 0x1b,al
    in al,0x18
    mov dx,0xfdc2
    mov al,0x20
    out dx,al
    mov al,2
    out 0x1a,al
    mov dx,0xfdc0
    mov ax,di
    cmp al,0x46
    mov al,0x22
    je .command
    mov al,0x23
.command:
    out dx,al
    inc dx
    xor al,al
    out dx,al
    out dx,al
    out dx,al
    out dx,al
    mov ax,si
    mov al,ah
    out dx,al
    mov ax,si
    out dx,al
%ifdef MDC_RUN
    mov ax,bp
    inc ax
    xchg al,ah
    out dx,al
    mov al,ah
    out dx,al
%else
    mov al,1
    out dx,al
    xor al,al
    out dx,al
%endif
    call hdd_wait
    jc .bad
    in al,0x18
    test al,4
    jz .bad
    clc
    jmp short .finish
.bad:
    stc
.finish:
    pushf
    mov al,6
    out 0x1a,al
    popf
%ifdef MDC_RUN
    pop bp
%endif
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; Drain the complete ten-byte MDC result, retaining status and model.
hdd_wait:
    push bx
    push cx
    push dx
    mov dx,0xfdc0
    mov cx,0xffff
.poll:
    in al,dx
    test al,0x40
    jnz .ready
    loop .poll
    stc
    jmp short .done
.ready:
    inc dx
    in al,dx
    mov bl,al
    mov cx,9
.drain:
    in al,dx
    cmp cx,6
    jne .next
    mov [cs:hdd_model],al
.next:
    loop .drain
    test bl,0x80
    jnz .error
    clc
    jmp short .done
.error:
    stc
.done:
    pop dx
    pop cx
    pop bx
    ret
hdd_model db 0
