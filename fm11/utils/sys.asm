; FM-11 SYS: transfer from current drive root to another native volume.
cpu 8086
bits 16
org 100h
start:
    push cs
    pop ds
    push cs
    pop es
    cld
    mov ah,30h
    int 21h
    cmp ax,0b02h
    je .version_ok
    jmp bad
.version_ok:
    mov ax,07a0h
    mov es,ax
    mov si,signature
    mov di,1ch
    mov cx,8
    repe cmpsb
    je .driver_ok
    jmp bad
.driver_ok:
    mov al,[es:28h]
    mov [boot_media],al
%ifdef FORMAT_BUILD
    cmp word [es:29h],4d46h ; 'FM'
    je .fmt_sig2
    jmp bad
.fmt_sig2:
    cmp word [es:2bh],3254h ; 'T2'
    je .fmt_sig_ok
    jmp bad
.fmt_sig_ok:
    mov al,[es:28h]
    mov [boot_media],al
%endif
    push cs
    pop es
    mov si,81h
    call spaces
    lodsb
    and al,0dfh
%ifdef FORMAT_BUILD
    cmp al,'H'
    jne .drive_letter
    mov bx,[si]
    and bx,0dfdfh
    cmp bx,4444h
    jne .drive_letter
    add si,2
    mov byte [whole_disk],1
    mov byte [target],8
    jmp short .colon
.drive_letter:
%endif
    sub al,'A'
    cmp al,11
    jbe .letter
    jmp usage
.letter:
    mov [target],al
    lodsb
    cmp al,':'
    je .colon
    jmp usage
.colon:
    call spaces
%ifdef FORMAT_BUILD
    cmp byte [si],'/'
    jne .no_switch
    inc si
    lodsb
    and al,0dfh
    cmp al,'S'
    je .system_switch
    jmp usage
.system_switch:
    mov byte [system_switch],1
    call spaces
.no_switch:
%endif
    cmp byte [si],13
    je .parsed
    jmp usage
.parsed:
%ifdef FORMAT_BUILD
    cmp byte [whole_disk],0
    je .volume_target
    call whole_prepare
    call select_format_media
    cmp byte [system_switch],0
    jne .geometry_ok
    jmp .ask
.volume_target:
%endif
    ; HDD-3 partition target support requires resident ABI.
    cmp byte [target],8
    jb .legacy_ok
    mov ax,07a0h
    mov es,ax
    cmp word [es:5bh],4448h
    jne .hdd_bad
    cmp word [es:5dh],3350h
    jne .hdd_bad
    cmp byte [es:5ah],0
    jne .hdd_bad
    cmp byte [es:59h],0
    jne .partition
    cmp byte [target],8
    jne .hdd_bad
    mov ax,[es:5fh]
    push cs
    pop es
    cmp ax,113
    jb .hdd_bad
    cmp ax,32768
    jae .hdd_bad
    mov [iplhdd+19],ax
    jmp short .legacy_ok
.partition:
    push cs
    pop es
    call partition_template
    mov byte [partition],1
    jmp short .legacy_ok
.hdd_bad:
    jmp bad
.legacy_ok:
    ; Protect the boot drive, including when the current drive is elsewhere.
    mov al,[target]
    cmp al,[boot_media]
    jne .not_boot
    jmp usage
.not_boot:
    mov ah,19h
    int 21h
    cmp al,[target]
    jne .different
    jmp usage
.different:
    add al,'A'
    mov [source_path],al
    mov al,[target]
    add al,'A'
    mov [dest_path],al
%ifdef FORMAT_BUILD
    ; The disk may be unformatted: select by resident physical mapping,
    ; not by reading any existing BPB or FAT.
    call select_format_media
    cmp byte [system_switch],0
    jne .geometry_ok
    jmp .ask
%else
    ; Read target BPB and match one of our three native layouts.
    mov al,[target]
    xor dx,dx
    mov cx,1
    mov bx,buffer
    int 25h
    pop dx
    jnc .read_ok
    jmp bad
.read_ok:
    ; Geometry must agree with the fixed target unit, not just any BPB.
    mov si,part_ipl
    cmp byte [partition],0
    jne .match_target
    mov si,ipl2d
    cmp byte [target],4
    jb .match_target
    mov si,ipl2hd
    cmp byte [target],8
    jb .match_target
    mov si,iplhdd
.match_target:
    call match
    je .selected
    jmp bad
.selected:
    mov [ipl],si
    ; Verify DOS's actual geometry independently of the disk BPB.
    mov dl,[target]
    inc dl
    mov ah,36h
    int 21h
    mov [unused],dx
    mov si,[ipl]
    cmp cx,512
    je .sector_ok
    jmp bad
.sector_ok:
    xor ch,ch
    mov cl,[si+13]
    cmp ax,cx
    je .cluster_ok
    jmp bad
.cluster_ok:
    mov ax,[si+19]
    sub ax,[si+14]
    sub ax,[si+22]
    sub ax,[si+22]
    mov bx,[si+17]
    mov cl,4
    shr bx,cl
    sub ax,bx
    xor dx,dx
    xor bx,bx
    mov bl,[si+13]
    div bx
    cmp ax,[unused]
    je .geometry_ok
    jmp bad
.geometry_ok:
%endif
%ifdef FORMAT_BUILD
.geometry_ok:
%endif
    ; Preflight source files before changing destination.
    mov si,names
    mov di,limits
    mov bp,3
.preflight:
    call set_names
    call load_file
    mov ax,[length]
    cmp ax,[di]
    jbe .limit_ok
    jmp bad
.limit_ok:
    cmp bp,3
    jne .next_check
    cmp ax,17408
    je .next_check
    jmp bad
.next_check:
    add si,12
    add di,2
    dec bp
    jnz .preflight
.ask:
%ifdef FORMAT_BUILD
    mov al,[target]
    add al,'A'
    mov [target_letter],al
%endif
    mov dx,confirm
%ifdef FORMAT_BUILD
    cmp byte [whole_disk],0
    je .prompt
    mov dx,whole_confirm
.prompt:
%endif
    mov ah,9
    int 21h
    mov ah,1
    int 21h
    and al,0dfh
    cmp al,'Y'
    je .confirmed
    mov ax,4c01h
    int 21h
.confirmed:
%ifndef FORMAT_BUILD
    cmp byte [partition],0
    je .copy_ready
    mov word [part_ipl+9],204eh
    mov bx,part_ipl
    xor dx,dx
    mov cx,1
    call absolute_write
    mov word [part_ipl+9],2050h
.copy_ready:
%endif
%ifdef FORMAT_BUILD
    cmp byte [whole_disk],0
    je .normal_format
    call whole_format
    mov dx,whole_success
    mov ah,9
    int 21h
    mov ax,4c00h
    int 21h
.normal_format:
    call format_volume
    cmp byte [system_switch],0
    jne .copy_system
    jmp .done
.copy_system:
%endif
    ; The fixed 36 KiB system payload follows the complete IPL sector.
    ; Derive its start from the native BPB (1 for 2D/HDD, 2 for 2HD).
    mov si,[ipl]
    mov ax,[si+14]
    sub ax,72
    mov [reserved],ax
    mov si,names
    mov bp,3
.copy:
    call set_names
    call load_file
    call store_file
    ; For system files only, zero-pad to their fixed reserved slots.
    cmp bp,1
    je .next
    push si
    push di
    push bp
    mov di,buffer
    add di,[length]
    mov cx,17408
    cmp bp,3
    je .pad
    mov cx,19456
.pad:
    sub cx,[length]
    xor ax,ax
    rep stosb
    mov cx,34
    cmp bp,3
    je .write
    mov cx,38
.write:
    mov dx,[reserved]
    add [reserved],cx
    mov bx,buffer
    call absolute_write
    pop bp
    pop di
    pop si
.next:
    add si,12
    dec bp
    jnz .copy
    ; Flush DOS file metadata before installing the final boot sector.
    mov ah,0dh
    int 21h
    mov bx,[ipl]
    mov cx,1
    cmp bx,ipl2hd
    jne .install_ipl
    ; Write the complete 1024-byte physical IPL sector at C0/H0/S1.
    ; Zero the second logical record rather than copying the next IPL.
    push cs
    pop es
    mov si,bx
    mov di,buffer
    mov cx,256
    cld
    rep movsw
    xor ax,ax
    mov cx,256
    rep stosw
    mov bx,buffer
    mov cx,2
.install_ipl:
    xor dx,dx
    call absolute_write
.done:
%ifdef FORMAT_BUILD
    mov ah,0dh
    int 21h
%endif
    mov dx,success
    mov ah,9
    int 21h
    mov ax,4c00h
    int 21h
; Construct native VBR from validated resident partition geometry.
; FORMAT accepts an unformatted partition; SYS requires an existing native VBR.
partition_template:
    mov ax,07a0h
    mov es,ax
    xor bx,bx
    mov bl,[target]
    sub bl,8
    shl bx,1
    mov ax,[es:bx+5fh]
    push cs
    pop es
    cmp ax,113
    jb .bad
    cmp ax,32768
    ja .bad
    mov [part_ipl+19],ax
%ifndef FORMAT_BUILD
    mov al,[target]
    xor dx,dx
    mov cx,1
    mov bx,buffer
    int 25h
    pop dx
    jc .bad
    cmp word [buffer+510],0aa55h
    jne .bad
    cmp word [buffer+3],4d46h
    jne .bad
    cmp word [buffer+5],3131h
    jne .bad
    cmp word [buffer+7],3248h
    jne .bad
    cmp word [buffer+9],2050h
    je .marker
    cmp word [buffer+9],204eh
    jne .bad
.marker:
    mov si,part_ipl
    call match
    jne .bad
%endif
    mov word [part_ipl+9],2050h
    ret
.bad:
    jmp bad
spaces:
    cmp byte [si],' '
    je .skip
    cmp byte [si],9
    jne .done
.skip:
    inc si
    jmp spaces
.done:
    ret
; Compare 13-byte BPB and preserve IPL address.
match:
    push si
    push di
    add si,11
    mov di,buffer+11
    mov cx,13
    repe cmpsb
    pop di
    pop si
    ret
set_names:
    push si
    push di
    push cx
    push si
    mov di,source_path+3
    mov cx,12
    rep movsb
    pop si
    mov di,dest_path+3
    mov cx,12
    rep movsb
    pop cx
    pop di
    pop si
    ret
load_file:
    push si
    push di
    push bp
    mov dx,source_path
    mov ax,3d00h
    int 21h
    jnc .opened
    jmp bad
.opened:
    mov bx,ax
    mov dx,buffer
    mov cx,20481
    mov ah,3fh
    int 21h
    jnc .read
    jmp bad
.read:
    or ax,ax
    jnz .nonempty
    jmp bad
.nonempty:
    mov [length],ax
    mov ah,3eh
    int 21h
    jnc .closed
    jmp bad
.closed:
    pop bp
    pop di
    pop si
    cmp bp,3
    jne .return
    cmp word [length],17408
    jne .incompatible
    push si
    push di
    push cx
    push es
    push cs
    pop es
    mov si,signature
    mov di,buffer+14848+1ch
    mov cx,8
    cld
    repe cmpsb
    pop es
    pop cx
    pop di
    pop si
    jne .incompatible
.return:
    ret
.incompatible:
    jmp bad
store_file:
    push si
    push di
    push bp
    mov dx,dest_path
    xor cx,cx
    mov ax,4301h
    int 21h ; missing destination is allowed; CREATE checks actual failure
    mov dx,dest_path
    xor cx,cx
    cmp bp,1
    je .create
    mov cx,7
.create:
    mov ah,3ch
    int 21h
    jnc .created
    jmp bad
.created:
    mov bx,ax
    mov dx,buffer
    mov cx,[length]
    mov ah,40h
    int 21h
    jnc .written
    jmp bad
.written:
    cmp ax,[length]
    je .full
    jmp bad
.full:
    mov ah,3eh
    int 21h
    jnc .closed
    jmp bad
.closed:
    pop bp
    pop di
    pop si
    ret
absolute_write:
    ; Snapshot the original request before DOS or the physical API can
    ; change any registers. These values are only displayed on error.
    mov [write_lba],dx
    mov [write_count],cx
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
%ifdef FORMAT_BUILD
    cmp byte [whole_disk],0
    je .dos_write
    call whole_raw_write
    jnc .ok
    mov word [write_status],0ffffh ; no DOS status on raw HDD path
    jmp write_failure
.dos_write:
%endif
    mov al,[target]
    int 26h
    pop si ; discard FLAGS left by INT 26h, retaining returned AX and CF
    jnc .ok
    mov [write_status],ax
    jmp write_failure
.ok:
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret
; The resident cause is meaningful when the hardware was actually called.
; DOS status is authoritative for DOS writes (including errors before I/O).
write_failure:
    mov ax,07a0h
    mov es,ax
    mov al,[es:67h]
    mov [write_hw_error],al
    mov dx,write_lba_msg
    mov ah,9
    int 21h
    mov ax,[write_lba]
    call print_hex_word
    mov dx,write_count_msg
    mov ah,9
    int 21h
    mov ax,[write_count]
    call print_hex_word
    mov dx,write_status_msg
    mov ah,9
    int 21h
    mov ax,[write_status]
    call print_hex_word
    mov dx,write_hw_msg
    mov ah,9
    int 21h
    mov al,[write_hw_error]
    call print_hex_byte
    jmp bad

print_hex_word:
    push ax
    mov al,ah
    call print_hex_byte
    pop ax
    ; Fall through for the low byte.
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

usage:
    mov dx,help
    jmp error
bad:
    mov dx,failed
%ifdef FORMAT_BUILD
    cmp byte [whole_started],0
    je error
    mov dx,whole_failed
%endif
error:
    mov ah,9
    int 21h
    mov ax,4c01h
    int 21h
signature db 'FM11SYS5'
target db 0
partition db 0
%ifndef FORMAT_BUILD
boot_media db 0
%endif
ipl dw 0
length dw 0
reserved dw 0
unused dw 0
write_lba dw 0
write_count dw 0
write_status dw 0
write_hw_error db 0
write_lba_msg db 13,10,'Write failed: LBA=',24h
write_count_msg db ' count=',24h
write_status_msg db ' DOS=',24h
write_hw_msg db ' HW=',24h
source_path db 'A:',92,12 dup(0)
dest_path db 'B:',92,12 dup(0)
names db 'IO.SYS',0,0,0,0,0,0
      db 'MSDOS.SYS',0,0,0
      db 'COMMAND.COM',0
limits dw 17408,19456,20480
%ifdef FORMAT_BUILD
%include 'fm11/utils/format.inc'
%else
help db 13,10,'Usage: SYS drive: (A: through L:, source = current drive)',13,10,24h
confirm db 13,10,'Replace target system files and boot area (Y/N)? ',24h
failed db 13,10,'System transfer failed. Target may be incomplete.',13,10,24h
success db 13,10,'System transferred.',13,10,24h
%endif
ipl2d incbin 'build/ipl_2d.bin'
ipl2hd incbin 'build/ipl_2hd.bin'
iplhdd incbin 'build/ipl_hdd.bin'
part_ipl:
    db 0ebh,1eh,90h,'FM11H2P '
    dw 512
    db 8
    dw 73
    db 2
    dw 128,0
    db 0f8h
    dw 12
    times 32-($-part_ipl) db 0
    db 0fah,0f4h,0ebh,0fdh
    times 510-($-part_ipl) db 0
    dw 0aa55h
%ifdef FORMAT_BUILD
; Two 10900-byte alternatives guarantee a DMA-safe track buffer.
buffer: times 21800 db 0
%else
buffer: times 20481 db 0
%endif
