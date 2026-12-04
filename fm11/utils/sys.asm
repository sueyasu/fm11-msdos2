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
    mov ax,0580h
    mov es,ax
    mov si,signature
    mov di,1ch
    mov cx,8
    repe cmpsb
    je .driver_ok
    jmp bad
.driver_ok:
%ifdef FORMAT_BUILD
    cmp word [es:29h],4d46h ; 'FM'
    je .fmt_sig2
    jmp bad
.fmt_sig2:
    cmp word [es:2bh],3154h ; 'T1'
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
    sub al,'A'
    cmp al,2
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
    ; Protect the boot drive, including when the current drive is elsewhere.
    cmp byte [target],0
    jne .not_boot
    jmp usage
.not_boot:
%endif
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
    mov si,ipl2d
    call match
    je .selected
    mov si,ipl2hd
    call match
    je .selected
    mov si,iplhdd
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
    sub ax,57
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
    cmp ax,8192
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
%ifdef FORMAT_BUILD
    call format_volume
    cmp byte [system_switch],0
    jne .copy_system
    jmp .done
.copy_system:
%endif
    mov si,names
    mov bp,3
    mov word [reserved],1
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
    mov cx,8192
    cmp bp,3
    je .pad
    mov cx,20480
.pad:
    sub cx,[length]
    xor ax,ax
    rep stosb
    mov cx,16
    cmp bp,3
    je .write
    mov cx,40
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
    xor dx,dx
    call absolute_write
    cmp word [ipl],ipl2hd
    jne .done
    ; 2HD C0/H0 is outside INT 26h. Four 128-byte sectors.
    mov di,ipl2hd
    xor ax,ax
.physical:
    push ax
    push di
    call 0580h:0024h
    pop di
    pop ax
    jnc .physical_ok
    jmp bad
.physical_ok:
    add di,128
    inc ax
    cmp ax,4
    jb .physical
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
    ret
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
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    mov al,[target]
    int 26h
    pop ax ; discard FLAGS left by INT 26h, preserving live CF
    jnc .ok
    jmp bad
.ok:
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret
usage:
    mov dx,help
    jmp error
bad:
    mov dx,failed
error:
    mov ah,9
    int 21h
    mov ax,4c01h
    int 21h
signature db 'FM11SYS1'
target db 0
ipl dw 0
length dw 0
reserved dw 0
unused dw 0
source_path db 'A:',92,12 dup(0)
dest_path db 'B:',92,12 dup(0)
names db 'IO.SYS',0,0,0,0,0,0
      db 'MSDOS.SYS',0,0,0
      db 'COMMAND.COM',0
limits dw 8192,20480,20480
%ifdef FORMAT_BUILD
%include 'fm11/utils/format.inc'
%else
help db 13,10,'Usage: SYS B: (source = current drive, target = another FM-11 volume)',13,10,'
ipl2d incbin 'build/ipl_2d.bin'
ipl2hd incbin 'build/ipl_2hd.bin'
iplhdd incbin 'build/ipl_hdd.bin'
%ifdef FORMAT_BUILD
; Two 10900-byte alternatives guarantee a DMA-safe track buffer.
buffer: times 21800 db 0
%else
buffer: times 20481 db 0
%endif

confirm db 13,10,'Replace target system files and boot area (Y/N)? 
ipl2d incbin 'build/ipl_2d.bin'
ipl2hd incbin 'build/ipl_2hd.bin'
iplhdd incbin 'build/ipl_hdd.bin'
buffer: times 20481 db 0

failed db 13,10,'System transfer failed. Target may be incomplete.',13,10,'
ipl2d incbin 'build/ipl_2d.bin'
ipl2hd incbin 'build/ipl_2hd.bin'
iplhdd incbin 'build/ipl_hdd.bin'
buffer: times 20481 db 0

success db 13,10,'System transferred.',13,10,'
ipl2d incbin 'build/ipl_2d.bin'
ipl2hd incbin 'build/ipl_2hd.bin'
iplhdd incbin 'build/ipl_hdd.bin'
buffer: times 20481 db 0

%endif
ipl2d incbin 'build/ipl_2d.bin'
ipl2hd incbin 'build/ipl_2hd.bin'
iplhdd incbin 'build/ipl_hdd.bin'
buffer: times 20481 db 0
