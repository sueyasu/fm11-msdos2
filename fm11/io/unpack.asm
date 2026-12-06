; Japanese IO.SYS boot wrapper. 8088/8086, no DOS/ROM calls.
; IPL loads 04000h..0AFFFh. Scratch 0B000h..0DFFFh and wrapper
; at 0E000h are above the loaded kernel. The packed stream is staged
; at 0E00:0200, extending at most to 10200h (128 KiB minimum RAM).
; Hardware remains at 0580:0; its unused tail holds any packed overflow.
; After unpacking, resident CODE goes back to 0400:0. SYSINIT
; remains in scratch at its paragraph-aligned offset and will
; perform its own existing relocation to the top of RAM.
cpu 8086
bits 16
org 0

%if RESIDENT_SIZE > 0x1800 || RESIDENT_SIZE >= IMAGE_SIZE
    %error Invalid resident size
%endif
%if IMAGE_SIZE > (BOOT_WORK_SEG-SCRATCH_SEG)*16
    %error Invalid scratch image size
%endif

    jmp near relocate
    jmp near boot_bad       ; offset 3 is restored before DOS starts
relocate:
    cli
    cld
    mov bp,ax              ; preserve IPL boot-media argument
    xor ax,ax
    mov ss,ax
    mov sp,0x3f00
    push bp
    push cs
    pop ds
    mov ax,BOOT_WORK_SEG
    mov es,ax
    xor si,si
    xor di,di
    mov cx,stub_end
    rep movsb
    ; Source DS still equals DRIVER_SEG. Assemble the stream from the
    ; driver slot and the unused tail after the actual hardware code.
    mov di,0x0200
    mov cx,PACKED_SIZE
    mov ax,0x1800
    sub ax,stub_end
    cmp cx,ax
    jbe .first_ready
    mov cx,ax
.first_ready:
    mov bx,cx
    rep movsb
    mov cx,PACKED_SIZE
    sub cx,bx
    mov si,0x1800+HARDWARE_SIZE
    rep movsb
    jmp BOOT_WORK_SEG:unpack

unpack:
    push cs
    pop ds
    mov si,0x0200
    mov ax,SCRATCH_SEG
    mov es,ax
    xor di,di
    xor dx,dx               ; DH = remaining flags, DL = flag bits
.decode:
    cmp di,IMAGE_SIZE
    je .copy
    cmp si,packed_end
    jae boot_bad
    or dh,dh
    jnz .token
    lodsb
    mov dl,al
    mov dh,8
.token:
    cmp si,packed_end
    jae boot_bad
    shr dl,1
    dec dh                  ; DEC preserves CF from SHR
    jc .match
    movsb
    jmp short .decode
.match:
    mov bx,si
    inc bx
    cmp bx,packed_end
    jae boot_bad
    lodsw
    mov cx,ax
    and ax,0x07ff
    inc ax                  ; distance = 1..2048
    cmp ax,di
    ja boot_bad
    mov cl,ch
    xor ch,ch
    shr cl,1
    shr cl,1
    shr cl,1
    add cx,3                ; length = 3..34
    mov bx,di
    add bx,cx
    cmp bx,IMAGE_SIZE
    ja boot_bad
    push ds
    push si
    push es
    pop ds
    mov si,di
    sub si,ax
    rep movsb               ; forward copy permits overlapping matches
    pop si
    pop ds
    jmp short .decode
.copy:
    cmp si,packed_end
    jne boot_bad
    push es
    pop ds
    mov ax,DRIVER_SEG
    mov es,ax
    xor si,si
    xor di,di
    mov cx,RESIDENT_SIZE
    rep movsb
    pop ax
    jmp DRIVER_SEG:0

boot_bad:
    cli
.halt:
    hlt
    jmp short .halt

stub_end:
packed_end equ 0x0200+PACKED_SIZE
; build_io.py checks stub and both packed extents after assembly.
