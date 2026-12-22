; FM-11 MDC transport (256-byte physical sectors).
; AX = physical LBA, BX = DMA bank-0 address, CL = DMA mode 46h/4Ah.
; All general registers preserved by hdd_sector. CF set on failure.
; Based on the FM-11 CP/M-86 MDC protocol (MIT), independently structured.
%ifdef MDC_RUN
%define MDC_LBA32 1
%endif
%ifdef MDC_RUN
; Shared 8237 DMA programming for FDD channels 0/1 and MDC channel 2.
; Address port = 10h+2*channel, count port = +1, bank port = 20h+channel.
; dma_program: AL=channel, BX=address, CX=count-1, DH=bank, DL=mode byte
; (direction bits plus channel). Masks the channel, programs address,
; count, bank and mode, and clears stale terminal count. The caller
; unmasks with dma_unmask after controller-specific setup.
; Destroys AX, DX. Preserves BX, CX, SI, DI, BP.
dma_program:
    push si
    push di
    mov si,dx
    xor ah,ah
    mov di,ax
    call dma_mask
    xor al,al
    out 0x1c,al
    mov dx,di
    shl dx,1
    add dx,0x10
    mov ax,bx
    out dx,al
    mov al,ah
    out dx,al
    inc dx
    mov ax,cx
    out dx,al
    mov al,ah
    out dx,al
    mov dx,di
    add dx,0x20
    mov ax,si
    mov al,ah
    out dx,al
    mov ax,si
    out 0x1b,al
    in al,0x18
    pop di
    pop si
    ret
; AL=channel. Destroys AX.
dma_mask:
    or al,4
    out 0x1a,al
    ret
dma_unmask:
    out 0x1a,al
    ret
; AL=channel. CF=1 if terminal count reached; AH=raw DMA status.
; Destroys AX, CX.
; IO.SYS only: the IPLs keep the inline channel-2 sequence below
; because stage 2 has no room for the generic helpers.
dma_terminal:
    mov cl,al
    in al,0x18
    mov ah,al
    shr al,cl
    test al,1
    jnz .reached
    clc
    ret
.reached:
    stc
    ret
%endif ; MDC_RUN

%ifdef MDC_RUN
; Wait until the MDC accepts a command, draining any stale result phase
; left by a timed-out command so it is never read as the next result
; (in particular as a SENSE model code). Bounded like the FDC idle
; wait, which covers spin-up and internal retries. On timeout CF=1,
; disk_error=2 and the failure is permanent for this request: the
; controller had the full wait and never became ready.
; Preserves all registers.
hdd_drain_ready:
    push ax
    push bx
    push cx
    push dx
    mov dx,0xfdc0
    mov bx,64
.again:
    mov cx,0xffff
.poll:
    in al,dx
    test al,0x40
    jnz .drain
    test al,0x80
    jnz .ready
    loop .poll
    dec bx
    jnz .again
    mov byte [cs:disk_error],2
    mov byte [cs:disk_retryable],0
    stc
    jmp short .done
.drain:
    inc dx
    mov cx,10
.drain_loop:
    in al,dx
    loop .drain_loop
    dec dx
    dec bx
    jnz .again
    mov byte [cs:disk_error],2
    mov byte [cs:disk_retryable],0
    stc
    jmp short .done
.ready:
    clc
.done:
    pop dx
    pop cx
    pop bx
    pop ax
    ret
%endif ; MDC_RUN

; Issue an MDC command: select FDC2, write AL to the command port and
; the two leading zero argument bytes. Returns DX=0xfdc1, AL=0.
; Destroys AX, DX.
mdc_command:
    push ax
    mov dx,0xfdc2
    mov al,0x20
    out dx,al
    pop ax
mdc_command_body:
    mov dx,0xfdc0
    out dx,al
    inc dx
    xor al,al
    out dx,al
    out dx,al
    ret

; The second-stage IPL inherits binary mode from the MBR and needs only READ.
%ifndef MDC_STAGE2
hdd_set_binary:
%ifdef MDC_RUN
    call hdd_drain_ready
    jc .done
%endif
    mov al,0x11
    call mdc_command
    mov al,0x70
    out dx,al
    xor al,al
    out dx,al
    jmp hdd_wait
%ifdef MDC_RUN
.done:
    ret
%endif

; SENSE result byte 4 identifies the MDC model.
hdd_check_model:
%ifdef MDC_RUN
    call hdd_drain_ready
    jc .done
%endif
    mov al,0x14
    call mdc_command
    out dx,al
    out dx,al
    call hdd_wait
    jc .done
%ifdef MDC_RUN
    push ax
    push bx
    mov al,[cs:hdd_model]
    mov bx,hdd_models
.scan:
    cmp byte [cs:bx],0
    je .unknown
    cmp al,[cs:bx]
    je .found
    add bx,5
    jmp short .scan
.found:
    mov [cs:hdd_detected],al
    mov ax,[cs:bx+1]
    mov [cs:hdd_capacity],ax
    mov ax,[cs:bx+3]
    mov [cs:hdd_capacity+2],ax
    clc
    jmp short .restore
.unknown:
    mov byte [cs:disk_error],7
    mov byte [cs:disk_retryable],0
    stc
.restore:
    pop bx
    pop ax
%else
    ; Whole-disk IPL supports exactly the five models below 16 MiB.
    mov al,[cs:hdd_model]
    cmp al,4
    je .small
    cmp al,5
    je .small
    cmp al,8
    jb .unsupported
    cmp al,10
    jbe .small
.unsupported:
    stc
    jmp short .done
.small:
    clc
%endif
.done:
    ret
%endif ; MDC_STAGE2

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
    mov al,2
    call dma_mask
    call hdd_drain_ready
    jc .bad
    mov cx,bp
    mov dx,di
    xor dh,dh
    mov al,2
    call dma_program
%else
    mov al,6
    out 0x1a,al
    xor al,al
    out 0x1c,al
    mov ax,bx
    out 0x14,al
    mov al,ah
    out 0x14,al
    mov al,0xff
    out 0x15,al
    xor al,al
    out 0x15,al
    out 0x22,al
    mov ax,di
    out 0x1b,al
    in al,0x18
%endif
    mov dx,0xfdc2
    mov al,0x20
    out dx,al
%ifdef MDC_RUN
    mov al,2
    call dma_unmask
%else
    mov al,2
    out 0x1a,al
%endif
    mov ax,di
    cmp al,0x46
    mov al,0x22
    je .command
    mov al,0x23
.command:
    call mdc_command_body
%ifdef MDC_LBA32
    mov ax,[cs:disk_lba_hi]
    xchg al,ah
    out dx,al
    mov al,ah
    out dx,al
%else
    out dx,al
    out dx,al
%endif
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
%ifdef MDC_RUN
    mov al,2
    call dma_terminal
    jnc .tc_bad
%else
    in al,0x18
    test al,4
    jz .bad
%endif
    clc
    jmp short .finish
%ifdef MDC_RUN
.tc_bad:
    mov byte [cs:disk_error],12
    mov byte [cs:disk_retryable],1
%endif
.bad:
    stc
.finish:
    pushf
%ifdef MDC_RUN
    mov al,2
    call dma_mask
%else
    mov al,6
    out 0x1a,al
%endif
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
%ifdef MDC_RUN
    ; Result never arrived; the retry path drains it if it comes late.
    mov byte [cs:disk_error],2
    mov byte [cs:disk_retryable],1
%endif
    stc
    jmp short .done
.ready:
    inc dx
    in al,dx
    mov bl,al
%ifdef MDC_RUN
    mov [cs:hdd_result],al
%endif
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
%ifdef MDC_RUN
    mov byte [cs:disk_error],12
    mov byte [cs:disk_retryable],1
%endif
    stc
.done:
    pop dx
    pop cx
    pop bx
    ret
hdd_model db 0
%ifdef MDC_RUN
; Last MDC result byte 0, retained for diagnostics.
hdd_result db 0
%endif

%ifdef MDC_RUN
; Model, total physical records (little-endian dword).
hdd_models:
    db 0x04
    dd 157*4*32
    db 0x05
    dd 157*6*32
    db 0x08
    dd 315*2*32
    db 0x09
    dd 315*4*32
    db 0x0a
    dd 315*6*32
    db 0x0c
    dd 315*8*32
    db 0x14
    dd 747*4*32
    db 0x15
    dd 747*7*32
    db 0x16
    dd 747*11*32
    db 0
hdd_detected db 0
hdd_capacity dd 0
%endif
