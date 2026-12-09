; Included by sys.asm with FORMAT_BUILD: share system-transfer implementation.
; Native geometry matches the embedded IPLs and IO.SYS BPBs.
select_format_media:
    xor ax,ax
    mov al,[target]
    shr al,1
    shr al,1
    mov [format_media],al
    mov bx,ax
    shl bx,1
    mov ax,[ipl_table+bx]
    cmp byte [partition],0
    je .selected
    mov ax,part_ipl
.selected:
    mov [ipl],ax
    ret

format_volume:
    ; DOS 2.11 function 0Dh flushes AND invalidates all disk buffers.
    mov ah,0dh
    int 21h
    cmp byte [format_media],2
    jne .floppy
    jmp .metadata
.floppy:
    mov dx,physical_msg
    mov ah,9
    int 21h
    mov byte [track_cyl],0
    mov byte [track_head],0
    mov byte [cylinders],40
    mov byte [track_sectors],16
    mov word [track_length],6400
    cmp byte [format_media],0
    je .track
    mov byte [cylinders],77
    mov byte [track_sectors],26
    mov word [track_length],10900
.track:
    call build_track
    mov al,[track_cyl]
    mov ah,[track_head]
    mov dl,[target]
    mov cx,[track_length]
    mov di,[track_ptr]
    call 07a0h:002dh
    jnc .track_ok
    jmp track_failure
.track_ok:
    inc byte [track_head]
    cmp byte [track_head],2
    jb .track
    mov byte [track_head],0
    inc byte [track_cyl]
    mov al,[track_cyl]
    cmp al,[cylinders]
    jb .track
.metadata:
    ; Clear reserved sectors, both FATs, and root directory. HDD data
    ; sectors are not overwritten. Physical floppies already contain E5h.
    push cs
    pop es
    mov di,buffer
    xor ax,ax
    mov cx,256
    rep stosw
    mov si,[ipl]
    mov ax,[si+22]
    shl ax,1
    add ax,73
    mov bx,[si+17]
    mov cl,4
    shr bx,cl
    add ax,bx
    mov [metadata_end],ax
    mov dx,0
.clear:
    mov cx,1
    mov bx,buffer
    call absolute_write
    inc dx
    cmp dx,[metadata_end]
    jb .clear
    ; Both FAT copies begin with media descriptor and reserved entries.
    mov si,[ipl]
    mov al,[si+21]
    mov [buffer],al
    mov word [buffer+1],0ffffh
    mov dx,73
    mov cx,1
    mov bx,buffer
    call absolute_write
    mov si,[ipl]
    add dx,[si+22]
    call absolute_write
    ; Install a nonbootable BPB sector first. SYS /S replaces it last.
    ; A nonbootable disk must never load erased reserved sectors as code.
    mov di,buffer
    xor ax,ax
    mov cx,256
    rep stosw
    mov si,[ipl]
    add si,3
    mov di,buffer+3
    mov cx,27
    rep movsb
    mov word [buffer],1eebh
    mov byte [buffer+2],90h
    mov word [buffer+32],0f4fah ; CLI; HLT
    mov word [buffer+34],0fdebH ; JMP back to HLT
    cmp byte [partition],0
    je .signature
    mov word [buffer+9],204eh ; FM11H2N: nonbootable partition
.signature:
    mov word [buffer+510],0aa55h
    xor dx,dx
    mov bx,buffer
    mov cx,1
    call absolute_write
    cmp byte [format_media],1
    jne .flush
    mov di,buffer
    xor ax,ax
.boot_side:
    mov dl,[target]
    call 07a0h:0024h
    jnc .side_ok
    jmp bad
.side_ok:
    add di,128
    inc ax
    cmp ax,4
    jb .boot_side
.flush:
    mov ah,0dh
    int 21h
    ret

track_failure:
    ; AX from resident FORMAT entry: AH=phase, AL=unmodified status.
    mov [track_error],ax
    mov dx,track_error_msg
    mov ah,9
    int 21h
    mov al,[track_cyl]
    call print_hex_byte
    mov dl,'/'
    mov ah,2
    int 21h
    mov al,[track_head]
    call print_hex_byte
    mov dx,phase_msg
    mov ah,9
    int 21h
    mov al,[track_error+1]
    call print_hex_byte
    mov dx,status_msg
    mov ah,9
    int 21h
    mov al,[track_error]
    call print_hex_byte
    jmp bad

print_hex_byte:
    push ax
    mov cl,4
    shr al,cl
    call print_nibble
    pop ax
    and al,0fh
print_nibble:
    and al,0fh
    add al,'0'
    cmp al,'9'
    jbe .digit
    add al,7
.digit:
    mov dl,al
    mov ah,2
    int 21h
    ret

build_track:
    push cs
    pop es
    ; Pick one of two buffers so 8237 DMA never crosses a 64 KiB page.
    mov ax,cs
    mov bx,16
    mul bx
    add ax,buffer
    mov bx,buffer
    cmp ax,65535-10900
    jbe .chosen
    add bx,10900
.chosen:
    mov [track_ptr],bx
    mov di,bx
    mov cx,[track_length]
    mov al,4eh
    rep stosb
    mov di,bx
    mov word [sector_bytes],256
    mov byte [size_code],1
    cmp byte [format_media],1
    jne .geometry
    cmp byte [track_cyl],0
    jne .geometry
    cmp byte [track_head],0
    jne .geometry
    mov word [sector_bytes],128
    mov byte [size_code],0
.geometry:
    mov bl,1
.sector:
    xor ax,ax
    mov cx,5
    rep stosb
    mov al,0feh
    stosb
    mov al,[track_cyl]
    stosb
    mov al,[track_head]
    stosb
    mov al,bl
    stosb
    mov al,[size_code]
    stosb
    mov al,0f7h
    stosb
    xor ax,ax
    mov cx,5
    rep stosb
    mov al,0fbh
    stosb
    mov cx,[sector_bytes]
    mov al,0e5h
    rep stosb
    mov al,0f7h
    stosb
    inc bl
    cmp bl,[track_sectors]
    jbe .sector
    ret

ipl_table dw ipl2d,ipl2hd,iplhdd
boot_media db 0
format_media db 0
system_switch db 0
track_cyl db 0
track_head db 0
cylinders db 0
track_sectors db 0
size_code db 0
track_length dw 0
track_ptr dw 0
sector_bytes dw 0
metadata_end dw 0
help db 13,10,'Usage: FORMAT drive: [/S] (A: through L:)',13,10
     db 'Boot and current drives are protected.',13,10,'$'
confirm db 13,10,'WARNING: ALL FILES on '
target_letter db 'B'
        db ': will be destroyed. Continue (Y/N)? $'
physical_msg db 13,10,'Physical floppy format...',13,10,'$'
failed db 13,10,'Format failed. Target may be incomplete.',13,10,'$'
success db 13,10,'Format complete.',13,10,'$'

track_error dw 0
track_error_msg db 13,10,'WRITE TRACK failed: C/H=',24h
phase_msg db ' phase=',24h
status_msg db ' status=',24h
