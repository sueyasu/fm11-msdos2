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

; FORMAT HDD does not use the old DOS DPBs, even if I: was a partition.
; Validate everything possible before the destructive confirmation.
whole_prepare:
    cmp byte [boot_media],8
    jae .protected
    mov ah,19h
    int 21h
    cmp al,8
    jae .protected
    add al,'A'
    mov [source_path],al
    mov ax,07a0h
    mov es,ax
    cmp word [es:55h],4448h
    jne .unsupported
    cmp word [es:57h],3144h
    jne .unsupported
    cmp word [es:5bh],4448h
    jne .unsupported
    cmp word [es:5dh],3350h
    jne .unsupported
    cmp byte [es:5ah],0
    jne .protected
    push cs
    pop es
    call 07a0h:0051h
    jc .unsupported
    or dx,dx
    jnz .unsupported
    shr bx,1
    cmp bx,113
    jb .unsupported
    mov [iplhdd+19],bx
    ret
.protected:
    mov dx,whole_protected
    jmp error
.unsupported:
    mov dx,whole_unsupported
    jmp error

whole_format:
    ; Flush old DOS buffers BEFORE invalidating the current HDD mappings.
    mov ah,0dh
    int 21h
    mov ax,07a0h
    mov es,ax
    mov byte [es:5ah],1
    mov byte [es:59h],1
    push cs
    pop es
    mov byte [whole_started],1
    call format_volume
    cmp byte [system_switch],0
    je .done
    call whole_install
.done:
    ret

; All writes go through the physical HDD API, not INT 26h or DOS files.
; Input DX=logical LBA, BX=buffer, CX=count. Split into <=8-sector runs.
; Called with the original registers saved by absolute_write.
whole_raw_write:
    push es
    push cs
    pop es
    mov di,bx
    mov bp,cx
.next:
    mov cx,bp
    cmp cx,8
    jbe .count
    mov cx,8
.count:
    mov ax,dx
    shl ax,1
    xor si,si
    call 07a0h:004dh
    jc .done
    add dx,cx
    sub bp,cx
    jz .ok
    mov ax,cx
    mov cl,9
    shl ax,cl
    add di,ax
    jmp short .next
.ok:
    clc
.done:
    pop es
    ret

; Only three system files are installed. Their maximum combined allocation
; is 15 clusters, so all FAT12 entries fit in the first 512-byte FAT sector.
; format_volume already zeroed the remainder of both FATs and the root.
; Keep the nonbootable VBR until all data, FATs, and directory entries exist.
whole_install:
    mov si,names
    mov bp,3
.file:
    call set_names
    call load_file
    ; Recheck lengths at the time of the actual read.
    mov ax,[length]
    cmp ax,20480
    ja .bad
    cmp bp,3
    jne .dos
    cmp ax,17408
    jne .bad
    jmp short .pad
.dos:
    cmp bp,2
    jne .pad
    cmp ax,19456
    ja .bad
.pad:
    push cs
    pop es
    cld
    mov di,buffer
    add di,ax
    mov cx,20480
    sub cx,ax
    xor ax,ax
    rep stosb
    ; Reserved boot payload: exact IO.SYS and MSDOS.SYS slots.
    cmp bp,1
    je .file_data
    mov dx,1
    mov cx,34
    cmp bp,3
    je .reserved
    mov dx,35
    mov cx,38
.reserved:
    mov bx,buffer
    call absolute_write
.file_data:
    mov ax,[length]
    add ax,4095
    mov cl,12
    shr ax,cl
    mov [whole_count],ax
    mov di,[whole_root_ptr]
    mov bx,[whole_cluster]
    mov [di+26],bx
    mov ax,[length]
    mov [di+28],ax
    add word [whole_root_ptr],32
    mov dx,bx
    sub dx,2
    shl dx,1
    shl dx,1
    shl dx,1
    add dx,105
    mov cx,[whole_count]
    shl cx,1
    shl cx,1
    shl cx,1
    mov bx,buffer
    call absolute_write
    ; Pack the FAT12 chain, preserving the neighbouring nibble.
    mov bx,[whole_cluster]
    mov cx,[whole_count]
.fat:
    mov ax,bx
    inc ax
    cmp cx,1
    jne .value
    mov ax,0fffh
.value:
    mov di,bx
    shr di,1
    add di,bx
    test bl,1
    jnz .odd
    and word [whole_fat+di],0f000h
    or word [whole_fat+di],ax
    jmp short .next
.odd:
    shl ax,1
    shl ax,1
    shl ax,1
    shl ax,1
    and word [whole_fat+di],000fh
    or word [whole_fat+di],ax
.next:
    inc bx
    loop .fat
    mov [whole_cluster],bx
    add si,12
    dec bp
    jz .finish
    jmp .file
.finish:
    mov bx,whole_fat
    mov cx,1
    mov dx,73
    call absolute_write
    mov dx,85
    call absolute_write
    mov bx,whole_root
    mov dx,97
    call absolute_write
    ; Publish the bootable sector last, after both FATs and root are valid.
    mov bx,iplhdd
    xor dx,dx
    call absolute_write
    ret
.bad:
    jmp bad

whole_disk db 0
whole_started db 0
whole_cluster dw 2
whole_count dw 0
whole_root_ptr dw whole_root
whole_fat db 0f8h,0ffh,0ffh
    times 509 db 0
whole_root:
    db 'IO      SYS',7
    times 10 db 0
    dw 0,21h,0
    dd 0
    db 'MSDOS   SYS',7
    times 10 db 0
    dw 0,21h,0
    dd 0
    db 'COMMAND COM',20h
    times 10 db 0
    dw 0,21h,0
    dd 0
    times 416 db 0
whole_confirm db 13,10,'WARNING: ALL PARTITIONS AND FILES on HDD will be destroyed. Continue (Y/N)? $'
whole_protected db 13,10,'FORMAT HDD requires FD boot/current drive and no pending reset.$'
whole_unsupported db 13,10,'FORMAT HDD requires a supported HDD smaller than 16 MiB.$'
whole_success db 13,10,'HDD format complete. RESET before accessing HDD.$'
whole_failed db 13,10,'HDD format failed. RESET before accessing HDD; disk may be incomplete.$'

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
    mov al,4eh
    cmp byte [size_code],0
    jne .fill
    mov al,0ffh
.fill:
    rep stosb
    mov di,bx
    cmp byte [size_code],0
    je .fm_index
    mov cx,80
    mov al,4eh
    rep stosb
    mov cx,12
    xor ax,ax
    rep stosb
    mov cx,3
    mov al,0f6h
    rep stosb
    mov al,0fch
    stosb
    mov cx,32
    mov al,4eh
    jmp short .index_gap
.fm_index:
    xor ax,ax
    stosb
    mov cx,40
    mov al,0ffh
    rep stosb
    mov cx,6
    xor ax,ax
    rep stosb
    mov al,0fch
    stosb
    mov cx,12
    mov al,0ffh
.index_gap:
    rep stosb
    mov bl,1
.sector:
    call format_sync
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
    call format_gap
    call format_sync
    mov al,0fbh
    stosb
    mov cx,[sector_bytes]
    mov al,0e5h
    rep stosb
    mov al,0f7h
    stosb
    call format_gap
    inc bl
    cmp bl,[track_sectors]
    jbe .sector
    ret

format_sync:
    xor ax,ax
    mov cx,6
    cmp byte [size_code],0
    je .emit
    mov cx,12
    rep stosb
    mov cx,3
    mov al,0f5h
.emit:
    rep stosb
    ret
format_gap:
    mov cx,10
    mov al,0ffh
    cmp byte [size_code],0
    je .emit
    mov cx,22
    mov al,4eh
.emit:
    rep stosb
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
     db '       FORMAT HDD [/S]',13,10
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

