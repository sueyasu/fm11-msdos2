cpu 8086
bits 16
org 0
; Far-call entry table at 07A0:0000.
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
call near detect_ram
retf
; OEM SYS extension: signature at 001Ch, entry at 0024h.
db 'FM11SYS4'
call near boot_side_write
retf
; Actual boot DOS unit (0..11) at 0028h; SYS/FORMAT ABI.
boot_media db 0
db 'FMT2'
call near format_track
retf
; Stage 5-A: 512-byte floppy transfer, ABI entries 0031h/0035h.
call near floppy_read_pair
retf
call near floppy_write_pair
retf
; AX=even physical LBA, DL=DOS unit 0..8, CX=logical sector count (1..8).
call near disk_read_run
retf
call near disk_write_run
retf
; 0041h: display mailbox command for IRQ initialization.
call near local_subcall
retf
; 0045h: AL=command, AH=first argument, BL=second argument.
; CF=transport or mailbox failure; AX=reply bytes (+3 high,+4 low).
call near jp_subcall
retf
; HDD-1 raw physical API (independent of DOS volume mapping).
; 0049h/004Dh: SI:AX physical LBA, CX=512-byte blocks (1..8), ES:DI buffer.
; 0051h: query AL=model, DX:BX=physical sector count; CF on failure.
call near hdd_raw_read
retf
call near hdd_raw_write
retf
call near hdd_query
retf
; Raw HDD ABI identification at 0055h.
db 'HDD1'
; 0059h: nonzero if whole-disk format is NOT permitted.
legacy_protect db 1
; 005Ah: FDISK has changed the disk; DOS HDD mappings are stale until reset.
hdd_stale db 0
db 'HDP3'
; 005Fh: four validated volume lengths (512-byte sectors); zero absent.
partition_lengths dw 0,0,0,0
; 0067h: last disk failure as an MS-DOS device error code (0=write
; protect, 2=not ready, 4=CRC, 6=seek, 7=unknown media, 8=sector not
; found, 10=write fault, 11=read fault, 12=general failure).
disk_error db 12
; Internal: nonzero if retrying can succeed. The pair is stored as
; one word (retryable in the high byte) to save slot space.
disk_retryable db 1
hdd_raw_read:
    push ax
    mov al,0x44
    jmp short hdd_raw_set
hdd_raw_write:
    push ax
    mov al,0x48
hdd_raw_set:
    mov [cs:mode],al
    pop ax
hdd_raw_run:
    dec cx
    cmp cx,7
    ja .bad
    inc cx
    mov [cs:run_count],cl
    mov [cs:disk_lba_hi],si
    mov byte [cs:hdd_raw],1
    push dx
    mov dx,2
    call disk_io
    pop dx
    ret
.bad:
    stc
    ret
hdd_query:
    push ds
    push cs
    pop ds
    call hdd_prepare
    jc .done
    xor ax,ax
    mov al,[hdd_detected]
    mov bx,[hdd_capacity]
    mov dx,[hdd_capacity+2]
.done:
    pop ds
    ret
boot_side_write:
    ; AX=128-byte IPL slice, DL=2HD DOS unit (4..7), ES:DI=buffer.
    cmp dl,4
    jb .invalid
    cmp dl,7
    ja .invalid
    push dx
    mov dh,dl
    and dh,3
    mov dl,3
    mov byte [cs:mode],0x48
    mov byte [cs:run_count],0
    call disk_io
    pop dx
    ret
.invalid:
    stc
    ret
; Disk: AX=256-byte sector index, DL=media (0=2D, 1=2HD, 2=HDD), ES:DI=buffer.
; 2HD index zero is C0/H1/S1; the FM boot side is not exposed to DOS.
; Local and serial: AL character, input returns CF=1 if no character.
disk_read:
    push ax
    mov al,0x44
    jmp short disk_set
disk_write:
    push ax
    mov al,0x48
disk_set:
    mov [cs:mode],al
    pop ax
    mov byte [cs:run_count],0
legacy_disk:
    mov word [cs:disk_lba_hi],0
    mov byte [cs:hdd_raw],0
    push dx
    xor dh,dh
    call disk_io
    pop dx
    ret
; AX = first physical LBA (even), DL = 0/1, ES:DI = 512-byte buffer.
; Both native geometries have an even number of sectors per side.
floppy_read_pair:
    push ax
    mov al,0x44
    jmp short floppy_set
floppy_write_pair:
    push ax
    mov al,0x48
floppy_set:
    mov [cs:mode],al
    pop ax
floppy_pair:
    cmp dl,1
    ja .invalid
    test ax,1
    jnz .invalid
    mov byte [cs:run_count],1
    jmp short legacy_disk
.invalid:
    stc
    ret
disk_read_run:
    push ax
    mov al,0x44
    jmp short disk_run_set
disk_write_run:
    push ax
    mov al,0x48
disk_run_set:
    mov [cs:mode],al
    pop ax
disk_run:
    cmp dl,8
    ja .invalid
    test ax,1
    jnz .invalid
    dec cx
    cmp cx,7
    ja .invalid
    inc cx
    mov [cs:run_count],cl
    push dx
    call decode_unit
    mov word [cs:disk_lba_hi],0
    mov byte [cs:hdd_raw],0
    call disk_io
    pop dx
    ret
.invalid:
    stc
    ret
; DL=unit 0..8 -> DL=controller 0/1/2, DH=physical drive 0..3.
decode_unit:
    mov dh,dl
    and dh,3
    shr dl,1
    shr dl,1
    ret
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
    mov [media],dx
    mov ax,0xff
    mov [dma_count],ax
    mov ax,0x2000
    mov [dma_address],ax
    xor ax,ax
    mov [dma_bank],ax
    mov ax,0x010c
    mov [disk_error],ax
    cmp byte [run_count],0
    je .single
    xor ax,ax
    mov ah,[run_count]
    shl ax,1
    dec ax
    mov [dma_count],ax
    mov ax,bx
.single:
    cmp dl,3
    jne .normal
    cmp ax,4
    jb .boot_side
    jmp .bad_geometry
.boot_side:
    mov byte [media],1
    mov word [dma_count],0x7f
    xor ax,ax
    mov [cyl],ax
    mov ax,bx
    inc ax
    mov [sector],al
    jmp .geometry
.normal:
    cmp dl,2
    jne .floppy
    mov [disk_lba],ax
    jmp .geometry
.floppy:
    cmp dl,0
    je .mini
    cmp ax,3978
    jb .hd_valid
    jmp .bad_geometry
.hd_valid:
    xor dx,dx
    mov cx,26
    div cx
    inc ax                 ; skip C0/H0 FM boot side
    inc dx
    mov [sector],dl
    mov dl,al
    and dl,1
    mov [head],dl
    shr ax,1
    mov [cyl],al
    jmp short .check_side
.mini:
    cmp ax,1280
    jb .mini_valid
    jmp .bad_geometry
.mini_valid:
    mov cl,5
    shr ax,cl
    mov [cyl],al
    mov ax,bx
    and al,31
    mov ah,al
    and al,15
    inc al
    mov [sector],al
    mov al,ah
    mov cl,4
    shr al,cl
    mov [head],al
.check_side:
    ; Reject runs crossing a side, even if a caller bypasses the DOS driver.
    mov al,[run_count]
    add al,al
    jnz .span
    inc al
.span:
    add al,[sector]
    dec al
    mov cl,16
    cmp byte [media],0
    je .limit
    mov cl,26
.limit:
    cmp al,cl
    jbe .geometry
    jmp .bad_geometry
.geometry:
    ; Fixed DMA bounce at physical 02000h, below IO.SYS load address.
    cmp byte [mode],0x48
    jne .start
    call bounce_copy
.start:
    cmp byte [media],2
    jne .fdc
    mov al,3
    mov [attempts],al
.retry_hdd:
    call transfer_hdd
    jnc .ok
    ; Permanent failures (bounds, protection, unknown model, controller
    ; never ready) are not retried. Retryable failures re-run SENSE;
    ; hdd_drain_ready first collects any late result phase.
    cmp byte [disk_retryable],0
    je .bad
    mov byte [hdd_ready],0
    dec byte [attempts]
    jnz .retry_hdd
    jmp short .bad
.bad_geometry:
    mov word [disk_error],0x0008
    jmp short .bad
.fdc:
    call transfer_floppy
    jnc .ok
.bad:
    stc
    jmp short .done
.ok:
    cmp byte [mode],0x44
    jne .good
    call bounce_copy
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
; Split a validated DOS run into independent physical sector commands.
; Keep the full bounce-buffer length for the caller's copy. The legacy
; single-sector path also covers 128-byte slices on the 2HD boot side.
; Copy between the user buffer and the fixed bounce buffer at 02000h;
; direction follows mode (48h copy in, 44h copy out). DS=CS on entry
; and exit. Destroys AX, CX, SI, DI, ES.
bounce_copy:
    mov si,0x2000
    mov di,[user_off]
    mov ax,[user_seg]
    mov es,ax
    xor ax,ax
    mov ds,ax
    cmp byte [cs:mode],0x44
    je .go
    xchg si,di
    push es
    pop ds
    xor ax,ax
    mov es,ax
.go:
    mov cx,[cs:dma_count]
    inc cx
    shr cx,1
    cld
    rep movsw
    push cs
    pop ds
    ret

transfer_floppy:
    push word [dma_count]
    xor cx,cx
    mov cl,[run_count]
    shl cx,1
    jcxz .single
    mov ax,0xff
    mov [dma_count],ax
    jmp short .next
.single:
    inc cx
.next:
    push cx
    mov al,3
    mov [attempts],al
.retry:
    call transfer
    jnc .success
    call invalidate_position
    call fdc_disk_error
    ; Write-protect is permanent for this request.
    cmp byte [disk_retryable],0
    je .give_up
    dec byte [attempts]
    jnz .retry
.give_up:
    pop cx
    stc
    jmp short .done
.success:
    pop cx
    dec cx
    jz .good
    inc byte [sector]
    add word [dma_address],256
    jmp short .next
.good:
    clc
.done:
    pop word [dma_count]
    ret

hdd_prepare:
    cmp byte [hdd_ready],0
    jne .ready
    call hdd_check_model
    jc .done
    call hdd_set_binary
    jc .done
    mov byte [hdd_ready],1
.ready:
    clc
.done:
    ret
transfer_hdd:
    call hdd_prepare
    jc .done
    ; Non-raw access is limited to validated whole-disk media.
    cmp byte [hdd_raw],0
    jne .bounds
    cmp byte [legacy_protect],0
    jne .protected
.bounds:
    ; Exclusive end = start + physical sector count. Compare full 32 bits.
    mov ax,[dma_count]
    mov cl,8
    shr ax,cl
    inc ax
    add ax,[disk_lba]
    mov dx,[disk_lba_hi]
    adc dx,0
    jc .range
    cmp dx,[hdd_capacity+2]
    ja .range
    jb .valid
    cmp ax,[hdd_capacity]
    ja .range
.valid:
    mov ax,[disk_lba]
    mov bx,0x2000
    mov cl,[mode]
    or cl,2
    mov dx,[dma_count]
    call hdd_run
.done:
    ret
.protected:
    xor ax,ax
    jmp short .permanent
.range:
    mov ax,8
.permanent:
    mov [disk_error],ax
    stc
    ret

disk_lba dw 0
disk_lba_hi dw 0
hdd_raw db 0
hdd_ready db 0

; AX=C/H (AL cylinder, AH head), DL=DOS unit 0..7, CX=stream bytes,
; ES:DI=DMA-safe track buffer. Preserve caller registers on success.
; CF=1: AH=failure phase, AL=raw status (FDC or DMA).
format_track:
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
    mov bx,0x0100
    mov [format_error],bx
    cmp dl,7
    ja .bad_range
    call decode_unit
    mov [media],dx
    mov [cyl],ax
    mov ax,0x010c
    mov [disk_error],ax
    mov ax,0x0101
    mov [sector],ax
    mov ax,0x4800
    mov [run_count],ax
    mov byte [fdc_command],0xf0
    mov ax,es
    mov bx,16
    mul bx
    add ax,di
    adc dx,0
    cmp dx,15
    ja .bad_range
    or cx,cx
    jz .bad_range
    mov bx,ax
    add bx,cx
    jnc .dma_ok
    or bx,bx
    jnz .bad_range
.dma_ok:
    mov [dma_address],ax
    mov [dma_bank],dl
    dec cx
    mov [dma_count],cx
    ; Force RESTORE at start of each new disk; subsequent seeks use cache.
    cmp byte [cyl],0
    jne .transfer
    cmp byte [head],0
    jne .transfer
    call invalidate_position
.transfer:
    call transfer
    ; Do not leave stale position on error (normal sector path shares cache).
    jnc .done
    call invalidate_position
    call fdc_disk_error
    jmp short .bad
.bad_range:
    mov word [disk_error],0x0008
.bad:
    stc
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
    jnc .return
    mov ax,[cs:format_error]
.return:
    ret

; The FDC track register is shared, but physical head positions are not.
; BX = controller*4 + drive; only called for floppy media.
position_index:
    xor bx,bx
    mov bl,[media]
    shl bx,1
    shl bx,1
    add bl,[drive]
    ret
invalidate_position:
    call position_index
    mov byte [pos+bx],0xff
    ret

; Convert the last FDC failure (format_error phase + raw status, mode)
; to an MS-DOS device error code in disk_error. Write-protect is the
; only permanent floppy failure; everything else may succeed on retry
; (including not-ready while the motor spins up).
fdc_disk_error:
    push ax
    mov ax,[format_error]
    cmp ah,6
    je .data
    cmp ah,3
    je .position
    cmp ah,4
    jne .other
.position:
    test al,0x80
    jnz .not_ready
    mov al,6
    jmp short .done
.other:
    ; Idle wait, poll timeout, DMA: absent or not-ready, else general.
    test al,0x80
    jz .general
.not_ready:
    mov al,2
    jmp short .done
.data:
    test al,0x80
    jnz .not_ready
    test al,0x40
    jz .not_wp
    cmp byte [mode],0x48
    jne .not_wp
    xor ax,ax
    jmp short .store
.not_wp:
    test al,0x10
    jz .not_rnf
    mov al,8
    jmp short .done
.not_rnf:
    test al,0x08
    jz .not_crc
    mov al,4
    jmp short .done
.not_crc:
    test al,0x20
    jz .not_wf
    cmp byte [mode],0x48
    jne .not_wf
    mov al,10
    jmp short .done
.not_wf:
    test al,0x02
    jz .general
    mov al,11
    cmp byte [mode],0x48
    jne .done
    dec al
    jmp short .done
.general:
    mov al,12
.done:
    mov ah,1
.store:
    mov [disk_error],ax
    pop ax
    ret

transfer:
    call position_index
    mov di,bx
    xor bx,bx
    mov bl,[media]
    mov si,bx
    mov ax,si
    call dma_mask
    mov dx,0xfd35
    mov al,[drive]
    or bl,bl
    jnz .select
    mov dl,0x1d
    or al,0x80                ; Mini-FDC motor on
.select:
    out dx,al
    sub dx,5
    mov byte [format_error+1],2
    call idle
    jnc .idle_ok
    cmp al,0xff
    je .fail
    ; BUSY stuck from an earlier failure: force interrupt once,
    ; forget the position, and wait for idle again.
    mov al,0xd0
    out dx,al
    in al,dx
    mov byte [pos+di],0xff
    call idle
    jc .fail
.idle_ok:
    cmp byte [pos+di],0xff
    jne .known
    mov byte [format_error+1],3
    mov al,0x0b
    call type1
    jnc $+5
    jmp near .fail
    mov byte [pos+di],0
.known:
    mov al,[pos+di]
    inc dx
    out dx,al
    dec dx
    cmp al,[cyl]
    je .positioned
    add dx,3
    mov al,[cyl]
    out dx,al
    sub dx,3
    mov byte [format_error+1],4
    mov al,0x1b
    call type1
    jnc $+5
    jmp near .fail
    mov al,[cyl]
    mov [pos+di],al
.positioned:
    mov bp,dx
    mov bx,[dma_address]
    mov cx,[dma_count]
    mov dh,[dma_bank]
    mov dl,[mode]
    mov ax,si
    or dl,al
    call dma_program
    mov dx,bp
    add dx,2
    mov al,[sector]
    out dx,al
    add dx,2
    mov al,[head]
    or si,si
    jz .side_ready
    mov ah,al
    or ah,[cyl]               ; standard C0/H0 is FM, all others MFM
    jz .side_ready
    or al,0x40
.side_ready:
    out dx,al
    mov ax,si
    call dma_unmask
    mov dx,bp
    mov al,[fdc_command]
    or al,al
    jnz .issue
    mov al,0x80
    cmp byte [mode],0x44
    je .issue
    mov al,0xa0
.issue:
    mov byte [format_error+1],5
    out dx,al
    mov cx,16
.command_delay:
    loop .command_delay
    ; READ must not fail on record type / deleted data mark (bits 5-6);
    ; WRITE keeps the full mask, WRITE TRACK its own.
    mov ah,0x9c
    cmp byte [fdc_command],0xf0
    je .track_mask
    cmp byte [mode],0x48
    jne .mask_ready
    mov ah,0xfc
    jmp short .mask_ready
.track_mask:
    mov ah,0xe4
.mask_ready:
    call disk_timer_start
.poll:
    in al,dx
    test al,ah
    jnz .fdc_error
    test al,3
    jz .complete
    call disk_timer_pending
    jz .poll
    jmp short .save_error
.fdc_error:
    mov byte [format_error+1],6
.save_error:
    mov [format_error],al
    jmp short .failed_saved
.complete:
    mov byte [format_error+1],7
    mov ax,si
    call dma_mask
    mov ax,si
    call dma_terminal
    mov [format_error],ah
    jc .success
    ; INDEX termination is valid for WRITE TRACK only.
    cmp byte [fdc_command],0xf0
    jne .failed_saved
    mov cx,128+16*338-22
    mov dx,0x11
    or si,si
    jz .track_count
    mov dl,0x13
    mov cx,128+26*338-22
    mov al,[cyl]
    or al,[head]
    jnz .track_count
    mov cx,4418
.track_count:
    mov bx,[dma_count]
    sub bx,cx
    jc .failed_saved
    xor al,al
    out 0x1c,al
    in al,dx
    mov ah,al
    in al,dx
    xchg al,ah
    cmp ax,bx
    ja .failed_saved
.success:
    clc
    ret
.failed_saved:
    mov ax,si
    call dma_mask
    mov dx,bp
    mov al,0xd0
    out dx,al
    in al,dx
    stc
    ret
.fail:
    ; Positioning failure: channel was masked on entry.
    mov [format_error],al
    stc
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
    call disk_timer_start
.poll:
    in al,dx
    cmp al,0xff
    je .absent
    test al,1
    jz .done
    call disk_timer_pending
    jz .poll
.absent:
    stc
.done:
    ret
format_error dw 0
dma_count dw 0xff
dma_address dw 0x2000
dma_bank db 0
fdc_command db 0
run_count db 0
mode db 0
media db 0
drive db 0
pos times 8 db 0xff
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
    push dx
    mov ah,al
    mov dx,0xfd07
    in al,dx
    test al,1
    jnz .ready
    call sub_timer_start        ; shared 0.5-second PTM deadline
.wait:
    in al,dx
    test al,1
    jnz .ready
    call disk_timer_pending
    jz .wait
    stc
    jmp short .done
.ready:
    dec dx
    mov al,ah
    out dx,al                  ; TEST cleared CF; DEC/MOV/OUT preserve it
.done:
    pop dx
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
    xor al,al
    call sub_wait
    jnc .halt
    jmp .failed
.halt:
    mov al,0x80
    out dx,al
    call sub_wait
    jnc .install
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
    push si
    mov si,jp_block_cmds
.jp_scan:
    cmp byte [cs:si],0
    je .jp_done
    cmp bl,[cs:si]
    je .jp_found
    inc si
    jmp short .jp_scan
.jp_found:
    pop si
    jmp short .jp_block
.jp_done:
    pop si
    cmp bl,0x34
    je .jp_second
    cmp bl,0x0c
    je .jp_second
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
.jp_block:
    ; SI points to payload (+3); length supplied via JP block wrapper.
    dec dx
    push si
    mov cx,[cs:jp_block_count]
    jmp .copy
.jp_second:
    mov al,[cs:jp_arg2]
    out dx,al
    jmp short .release
.single:
    xor al,al
    out dx,al
.release:
    xor al,al
    mov dx,SUB_CPU_CTRL
    out dx,al
    call sub_wait
    jc .failed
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

; DX=FD05, AL=expected bit 7 (0 or 0x80). CF=1 on timeout.
; Serialized foreground disk/console requests share T3; IRQs don't use it.
sub_wait:
    mov cl,al
    in al,dx
    xor al,cl
    jns .ok
    call sub_timer_start
.poll:
    in al,dx
    xor al,cl
    jns .ok
    call disk_timer_pending
    jz .poll
    stc
    ret
.ok:
    ; XOR above cleared CF.
    ret


jp_block_cmds db 0x01,0x07,0x0d,0x15,0x08,0x09,0
jp_arg2 db 0
jp_block_count dw 0
jp_subcall:
    mov [cs:jp_arg2],bl
    mov [cs:jp_block_count],cx
    call local_subcall
    jc .done
    push ax
    push dx
    mov dx,SUB_MAILBOX
    in al,dx
    or al,al
    jz .ok
    stc
    jmp short .restore
.ok:
    clc
.restore:
    pop dx
    pop ax
.done:
    ret

; Non-destructive RAM detection, same 8 KiB boundary scheme as CP/M-86.
; Returns AX = exclusive RAM end in paragraphs (FF00h for 1 MiB).
; Only called before SYSINIT, interrupts disabled, stack below image.
detect_ram:
    push bx
    push cx
    push dx
    push di
    push ds
    push es
    xor ax,ax
    mov ds,ax
    mov di,0x0500
    mov al,[di]
    mov byte [di],0x5a
    mov bx,0x1000
    mov cx,120
.probe:
    mov es,bx
    mov dl,[es:di]
    mov byte [es:di],0x55
    cmp byte [es:di],0x55
    jne .absent
    cmp byte [di],0x5a
    jne .absent
    mov byte [es:di],0xaa
    cmp byte [es:di],0xaa
    jne .absent
    cmp byte [di],0x5a
    jne .absent
    mov [es:di],dl
    add bx,0x0200
    loop .probe
    mov bx,0xff00
    jmp short .done
.absent:
    mov [es:di],dl
.done:
    mov [di],al
    mov ax,bx
    pop es
    pop ds
    pop di
    pop dx
    pop cx
    pop bx
    ret

%define MDC_RUN 1
; PTM timer 3: 19200 Hz / 8, 15 s, continuous, no IRQ.
; Explicitly acknowledge stale timeout. All registers and flags preserved.
; Clock IRQ only reads the PTM; no ISR writes the shared MSB latch.
; Pending preserves registers and returns ZF=1 before expiry.
disk_timer_start:
    push ax
    mov ax,0x9f8c
    jmp short timer_load
sub_timer_start:
    push ax
    mov ax,0xaf04           ; 1199 = 0.5 s at 2400 Hz
timer_load:
    push dx
    pushf
    cli
    mov dx,0xfd3e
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

%include "fm11/io/mdc.inc"

