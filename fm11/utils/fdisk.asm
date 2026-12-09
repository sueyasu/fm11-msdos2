; FM-11 native HDD partition manager. DOS 2.11 / 8086.
cpu 8086
bits 16
org 100h
start:
    push cs
    pop ds
    push cs
    pop es
    cld
    mov ax,07a0h
    mov es,ax
    cmp word [es:55h],4448h
    jne bad
    cmp word [es:57h],3144h
    jne bad
    cmp word [es:5bh],4448h
    jne bad
    cmp word [es:5dh],3350h
    jne bad
    mov al,[es:28h]
    mov [bootunit],al
    push cs
    pop es
    call 07a0h:0051h
    jc bad
    mov [model],al
    shr dx,1
    rcr bx,1
    mov [capacity],bx
    mov [capacity+2],dx
    mov si,81h
    call spaces
    cmp byte [si],13
    je list
    cmp byte [si],'/'
    jne usage
    inc si
    mov di,cmd_list
    call token
    jnc .list
    mov di,cmd_init
    call token
    jnc .init
    mov di,cmd_active
    call token
    jc usage
    call spaces
    lodsb
    sub al,'1'
    cmp al,3
    ja usage
    mov [slot],al
    call spaces
    cmp byte [si],13
    jne usage
    jmp active
.list:
    call spaces
    cmp byte [si],13
    jne usage
    jmp list
.init:
    call spaces
    cmp byte [si],13
    jne usage
    jmp initialize

; Compare token, case insensitive, leave SI unchanged on mismatch.
token:
    push si
.next:
    mov al,[di]
    inc di
    or al,al
    jz .end
    mov ah,[si]
    inc si
    and ah,0dfh
    cmp al,ah
    jne .bad
    jmp short .next
.end:
    cmp byte [si],13
    je .ok
    cmp byte [si],' '
    je .ok
    cmp byte [si],9
    jne .bad
.ok:
    pop ax
    clc
    ret
.bad:
    pop si
    stc
    ret
spaces:
    cmp byte [si],' '
    je .skip
    cmp byte [si],9
    jne .done
.skip:
    inc si
    jmp short spaces
.done:
    ret

; Read or write logical disk LBA SI:AX via physical transport.
read_lba:
    push ax
    push si
    shl ax,1
    rcl si,1
    jc .overflow
    call 07a0h:0049h
    jmp short .done
.overflow:
    stc
.done:
    pop si
    pop ax
    ret
write_lba:
    push ax
    push si
    shl ax,1
    rcl si,1
    jc .overflow
    call 07a0h:004dh
    jmp short .done
.overflow:
    stc
.done:
    pop si
    pop ax
    ret
read_mbr:
    xor ax,ax
    xor si,si
    mov di,mbr
    mov cx,1
    call read_lba
    jc bad
    ret
native_mbr:
    cmp word [mbr+510],0aa55h
    jne .bad
    cmp word [mbr+3],4d46h
    jne .bad
    cmp word [mbr+5],3131h
    jne .bad
    cmp word [mbr+7],424dh
    jne .bad
    cmp word [mbr+9],2052h
    jne .bad
    clc
    ret
.bad:
    stc
    ret
list:
    mov dx,capacity_msg
    call print
    mov ax,[capacity+2]
    call hexword
    mov ax,[capacity]
    call hexword
    call newline
    call read_mbr
    call native_mbr
    jc .unknown
    mov dx,list_msg
    call print
    mov bp,0
    mov di,mbr+446
.row:
    mov dx,bp
    add dl,'I'
    call putc
    mov dl,':'
    call putc
    mov dl,' '
    call putc
    mov dl,'-'
    cmp byte [di],80h
    jne .flag
    mov dl,'*'
.flag:
    call putc
    mov dl,' '
    call putc
    mov ax,[di+10]
    call hexword
    mov ax,[di+8]
    call hexword
    mov dl,' '
    call putc
    mov ax,[di+14]
    call hexword
    mov ax,[di+12]
    call hexword
    call newline
    add di,16
    inc bp
    cmp bp,4
    jb .row
    jmp success
.unknown:
    mov dx,unknown_msg
    call print
    jmp success

; Mutating commands only while booted and running from a floppy.
protect:
    cmp byte [bootunit],8
    jae bad
    mov ah,19h
    int 21h
    cmp al,8
    jae bad
    mov ax,07a0h
    mov es,ax
    cmp byte [es:5ah],0
    push cs
    pop es
    jne bad
    ret
confirm:
    call print
    mov ah,1
    int 21h
    and al,0dfh
    cmp al,'Y'
    jne cancelled
    call newline
    ; Flush DOS before changing physical partition metadata.
    mov ah,0dh
    int 21h
    mov ax,07a0h
    mov es,ax
    mov byte [es:5ah],1
    mov byte [es:59h],1
    push cs
    pop es
    ret
active:
    call protect
    call read_mbr
    call native_mbr
    jc bad
    xor bx,bx
    mov bl,[slot]
    mov cl,4
    shl bx,cl
    cmp byte [mbr+bx+450],1
    jne bad
    cmp word [mbr+bx+458],113
    jb bad
    cmp word [mbr+bx+460],0
    jne bad
    mov dx,active_msg
    call confirm
    mov di,mbr+446
    mov cx,4
.clear:
    mov byte [di],0
    add di,16
    loop .clear
    xor bx,bx
    mov bl,[slot]
    mov cl,4
    shl bx,cl
    mov byte [mbr+bx+446],80h
    jmp commit_mbr

initialize:
    call protect
    ; Construct the complete table before asking for confirmation.
    mov si,mbr_template
    mov di,mbr
    mov cx,256
    rep movsw
    mov ax,[capacity]
    mov dx,[capacity+2]
    sub ax,16
    sbb dx,0
    jc bad
    mov [remaining],ax
    mov [remaining+2],dx
    mov word [position],16
    mov word [position+2],0
    mov di,mbr+446
    xor bp,bp
.plan:
    mov ax,[remaining]
    cmp word [remaining+2],0
    jne .maximum
    cmp ax,113
    jb .planned
    cmp ax,32768
    jbe .size
.maximum:
    mov ax,32768
.size:
    mov byte [di+4],1
    mov word [di+1],0fffeh
    mov byte [di+3],0ffh
    mov word [di+5],0fffeh
    mov byte [di+7],0ffh
    mov [di+12],ax
    mov bx,[position]
    mov [di+8],bx
    mov bx,[position+2]
    mov [di+10],bx
    add [position],ax
    adc word [position+2],0
    sub [remaining],ax
    sbb word [remaining+2],0
    add di,16
    inc bp
    cmp bp,4
    jb .plan
.planned:
    or bp,bp
    jz bad
    mov byte [mbr+446],80h
    mov dx,init_msg
    call confirm
    ; Invalidate old MBR before writing any new volume metadata.
    xor ax,ax
    xor si,si
    mov di,zeros
    mov cx,1
    call write_lba
    jc bad
    mov bp,mbr+446
.volume:
    cmp byte [ds:bp+4],1
    jne .stage
    mov ax,[ds:bp+8]
    mov si,[ds:bp+10]
    mov dx,105
.zero:
    mov cx,8
    cmp dx,cx
    jae .run
    mov cx,dx
.run:
    mov di,zeros
    call write_lba
    jc bad
    add ax,cx
    jnc .advance
    inc si
.advance:
    sub dx,cx
    jnz .zero
    ; Valid nonbootable VBR + two initial FAT sectors.
    mov ax,[ds:bp+12]
    mov [vbr+19],ax
    mov ax,[ds:bp+8]
    mov si,[ds:bp+10]
    mov di,vbr
    mov cx,1
    call write_lba
    jc bad
    add ax,73
    jnc .fat1
    inc si
.fat1:
    mov di,fat
    call write_lba
    jc bad
    add ax,12
    jnc .fat2
    inc si
.fat2:
    call write_lba
    jc bad
    add bp,16
    cmp bp,mbr+510
    jb .volume
.stage:
    mov ax,1
    xor si,si
    mov cx,1
    mov di,stage_template
    call write_lba
    jc bad
commit_mbr:
    xor ax,ax
    xor si,si
    mov cx,1
    mov di,mbr
    call write_lba
    jc bad
    mov dx,reboot_msg
    call print
success:
    mov ax,4c00h
    int 21h
cancelled:
    mov dx,cancel_msg
    call print
    mov ax,4c02h
    int 21h
usage:
    mov dx,usage_msg
    jmp short error
bad:
    mov dx,error_msg
error:
    call print
    mov ax,4c01h
    int 21h
print:
    push ax
    mov ah,9
    int 21h
    pop ax
    ret
putc:
    push ax
    mov ah,2
    int 21h
    pop ax
    ret
newline:
    mov dx,crlf
    jmp print
hexword:
    push ax
    push bx
    push cx
    push dx
    mov bx,ax
    mov cx,4
.digit:
    rol bx,1
    rol bx,1
    rol bx,1
    rol bx,1
    mov dl,bl
    and dl,15
    add dl,'0'
    cmp dl,'9'
    jbe .emit
    add dl,7
.emit:
    call putc
    loop .digit
    pop dx
    pop cx
    pop bx
    pop ax
    ret
; "/" is unchanged by case normalization (0DFh would clear bit 5).
cmd_list db 'LIST',0
cmd_init db 'INIT',0
cmd_active db 'ACTIVE',0
usage_msg db 13,10,'FDISK [/LIST | /INIT | /ACTIVE 1-4]',13,10,24h
capacity_msg db 'Disk logical sectors (hex): ',24h
list_msg db 'Drive Active Start    Length (hex)',13,10,24h
unknown_msg db 'No native FM-11 partition table.',13,10,24h
init_msg db 'WARNING: ALL HDD PARTITIONS AND FILES WILL BE LOST. Continue (Y/N)? ',24h
active_msg db 'Change active HDD partition (Y/N)? ',24h
reboot_msg db 'Partition table changed. RESET from floppy before accessing HDD.',13,10,24h
cancel_msg db 13,10,'Cancelled.',13,10,24h
error_msg db 13,10,'FDISK failed. If writing started, reset and inspect disk.',13,10,24h
crlf db 13,10,24h
model db 0
bootunit db 0
slot db 0
capacity dd 0
remaining dd 0
position dd 0
mbr_template incbin 'build/ipl_mbr.bin'
stage_template incbin 'build/ipl_hdd2.bin'
mbr times 512 db 0
vbr:
    db 0ebh,1eh,90h,'FM11H2N '
    dw 512
    db 8
    dw 73
    db 2
    dw 128,0
    db 0f8h
    dw 12
    times 32-($-vbr) db 0
    db 0fah,0f4h,0ebh,0fdh
    times 510-($-vbr) db 0
    dw 0aa55h
fat db 0f8h,0ffh,0ffh
    times 509 db 0
zeros times 4096 db 0
