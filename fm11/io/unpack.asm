; Japanese IO.SYS boot wrapper. 8088/8086, no DOS/ROM calls.
; Complete IO (driver, SYSINIT, hardware) is compressed on disk.
; Move only this wrapper above the scratch image, then expand directly
; from 0400:stub_end. No source is overwritten before decode finishes.
; Restore driver at 0400:0, hardware at 0580:0, leave SYSINIT in
; scratch for its existing relocation. The loaded kernel is untouched.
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
    jmp BOOT_WORK_SEG:unpack

unpack:
    mov ax,DRIVER_SEG
    mov ds,ax
    mov si,stub_end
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
    and ax,(1<<DISTANCE_BITS)-1
    inc ax                  ; distance = 1..window
    cmp ax,di
    ja boot_bad
    mov cl,ch
    xor ch,ch
%rep DISTANCE_BITS-8
    shr cl,1
%endrep
    add cx,3                ; length from upper match bits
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
    ; Hardware is the last part of the expanded image, with no
    ; linker relocations. Restore it at the original fixed segment.
    mov ax,0580h
    mov es,ax
    mov si,LINKED_SIZE
    xor di,di
    mov cx,HARDWARE_SIZE
    rep movsb
    pop ax
    jmp DRIVER_SEG:0

boot_bad:
    cli
.halt:
    hlt
    jmp short .halt

stub_end:
packed_end equ stub_end+PACKED_SIZE
; build_io.py checks the entire packed disk extent after assembly.
