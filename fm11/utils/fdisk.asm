; FM-11 native interactive partition editor. All edits staged until w.
cpu 8086
bits 16
org 100h
start:
    push cs
    pop ds
    push cs
    pop es
    cld
    mov si,81h
.skip:
    lodsb
    cmp al,' '
    je .skip
    cmp al,9
    je .skip
    cmp al,13
    jne usage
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
    shr dx,1
    rcr bx,1
    mov [capacity],bx
    mov [capacity+2],dx
    call read_mbr
    call native_mbr
    jc .foreign
    call validate_table
    jc .foreign
    mov byte [native],1
    jmp short .banner
.foreign:
    mov dx,unknown_msg
    call print
.banner:
    mov dx,banner_msg
    call print
loop_cmd:
    mov dx,prompt
    call line
    cmp byte [input+1],1
    jne loop_cmd
    mov al,[input+2]
    or al,20h
    cmp al,'m'
    je help
    cmp al,'p'
    je list
    cmp al,'q'
    je quit
    cmp al,'o'
    je empty
    cmp al,'c'
    je clear_table
    cmp al,'w'
    je save
    cmp byte [native],1
    jne need_table
    cmp al,'n'
    je create
    cmp al,'d'
    je delete
    cmp al,'a'
    je active
help:
    mov dx,help_msg
    call print
    jmp loop_cmd
need_table:
    mov dx,unknown_msg
    call print
    jmp loop_cmd
quit:
    mov ax,4c00h
    int 21h
empty:
    mov dx,empty_msg
    call yes
    jc loop_cmd
    mov si,mbr_template
    mov di,mbr
    mov cx,256
    rep movsw
    mov byte [native],1
    mov byte [dirty],1
    mov byte [replace_table],1
    mov byte [newmask],0
    jmp loop_cmd
clear_table:
    mov dx,clear_msg
    call yes
    jc loop_cmd
    ; Stage an unsigned, zero-filled LBA 0, not an empty native MBR.
    push cs
    pop es
    cld
    mov di,mbr
    xor ax,ax
    mov cx,256
    rep stosw
    mov byte [native],0
    mov byte [dirty],1
    mov byte [replace_table],0
    mov byte [newmask],0
    jmp loop_cmd
line:
    call print
    mov byte [input+1],0
    mov dx,input
    mov ah,0ah
    int 21h
    call newline
    ret
yes:
    call line
    cmp byte [input+1],1
    jne .no
    mov al,[input+2]
    or al,20h
    cmp al,'y'
    jne .no
    clc
    ret
.no:
    stc
    ret
slot_input:
    mov dx,slot_msg
    call line
    cmp byte [input+1],1
    jne .bad
    mov al,[input+2]
    sub al,'1'
    cmp al,3
    ja .bad
    mov [slot],al
    xor ah,ah
    mov bx,ax
    mov cl,4
    shl bx,cl
    add bx,mbr+446
    clc
    ret
.bad:
    stc
    ret
slot_bit:
    mov cl,[slot]
    mov al,1
    shl al,cl
    ret
validate_table:
    mov byte [active_count],0
    mov di,mbr+446
.outer:
    cmp byte [di+4],0
    jne .used
    mov ax,[di+8]
    or ax,[di+10]
    or ax,[di+12]
    or ax,[di+14]
    jnz .bad
    cmp byte [di],0
    jne .bad
    jmp .next
.used:
    cmp byte [di+4],1
    jne .bad
    cmp byte [di],0
    je .flag
    cmp byte [di],80h
    jne .bad
    inc byte [active_count]
    cmp byte [active_count],1
    ja .bad
.flag:
    cmp word [di+14],0
    jne .bad
    mov cx,[di+12]
    cmp cx,113
    jb .bad
    cmp cx,32768
    ja .bad
    mov ax,[di+8]
    mov dx,[di+10]
    or dx,dx
    jnz .start_ok
    cmp ax,2
    jb .bad
.start_ok:
    add ax,cx
    adc dx,0
    jc .bad
    cmp dx,[capacity+2]
    ja .bad
    jb .end_ok
    cmp ax,[capacity]
    ja .bad
.end_ok:
    mov [endpos],ax
    mov [endpos+2],dx
    mov bx,mbr+446
.overlap:
    cmp bx,di
    jae .next
    cmp byte [bx+4],0
    je .prev
    mov ax,[bx+8]
    mov dx,[bx+10]
    cmp dx,[endpos+2]
    ja .prev
    jb .other_end
    cmp ax,[endpos]
    jae .prev
.other_end:
    add ax,[bx+12]
    adc dx,0
    cmp dx,[di+10]
    jb .prev
    ja .bad
    cmp ax,[di+8]
    ja .bad
.prev:
    add bx,16
    jmp short .overlap
.next:
    add di,16
    cmp di,mbr+510
    jb .outer
    clc
    ret
.bad:
    stc
    ret
list:
    mov dx,capacity_msg
    call print
    mov ax,[capacity]
    mov dx,[capacity+2]
    call decimal
    call newline
    cmp byte [native],1
    jne need_table
    mov dx,list_msg
    call print
    xor bp,bp
    mov di,mbr+446
.row:
    cmp byte [di+4],0
    je .next
    mov dx,bp
    add dl,'1'
    call putc
    mov dx,space3
    call print
    mov dx,bp
    add dl,'I'
    call putc
    mov dl,':'
    call putc
    ; Drive field ends at column 10; right-align Boot at column 14.
    mov dx,space7
    call print
    mov dl,'-'
    cmp byte [di],80h
    jne .flag
    mov dl,'*'
.flag:
    call putc
    mov dl,' '
    call putc
    mov ax,[di+8]
    mov dx,[di+10]
    mov byte [decimal_width],10
    call decimal
    mov dl,' '
    call putc
    mov ax,[di+12]
    xor dx,dx
    mov byte [decimal_width],7
    call decimal
    mov dl,' '
    call putc
    mov ax,[di+12]
    xor dx,dx
    mov bx,2048
    div bx
    xor dx,dx
    mov byte [decimal_width],4
    call decimal
    mov dx,mib_msg
    call print
.next:
    add di,16
    inc bp
    cmp bp,4
    jb .row
    jmp loop_cmd
delete:
    call slot_input
    jc invalid
    cmp byte [bx+4],1
    jne invalid
    push bx
    mov dx,delete_msg
    call yes
    pop bx
    jc loop_cmd
    mov di,bx
    xor ax,ax
    mov cx,8
    rep stosw
    call slot_bit
    not al
    and [newmask],al
    mov byte [dirty],1
    jmp loop_cmd
active:
    call slot_input
    jc invalid
    cmp byte [bx+4],1
    jne invalid
    mov al,[bx]
    xor al,80h
    mov di,mbr+446
    mov cx,4
.clear:
    mov byte [di],0
    add di,16
    loop .clear
    mov [bx],al
    mov byte [dirty],1
    jmp loop_cmd
; Find largest free extent, capped at 32768 sectors, lowest start on ties.
find_gap:
    mov word [position],16
    mov word [position+2],0
    mov word [bestlen],0
.again:
    mov ax,[capacity]
    mov dx,[capacity+2]
    mov [endpos],ax
    mov [endpos+2],dx
    mov word [nearest],0
    mov di,mbr+446
.scan:
    cmp byte [di+4],1
    jne .next
    mov dx,[di+10]
    mov ax,[di+8]
    cmp dx,[position+2]
    jb .before
    ja .compare
    cmp ax,[position]
    jae .compare
.before:
    add ax,[di+12]
    adc dx,0
    cmp dx,[position+2]
    jb .next
    ja .cover
    cmp ax,[position]
    jbe .next
.cover:
    mov [position],ax
    mov [position+2],dx
    jmp .again
.compare:
    cmp dx,[endpos+2]
    ja .next
    jb .take
    cmp ax,[endpos]
    jae .next
.take:
    mov [endpos],ax
    mov [endpos+2],dx
    mov [nearest],di
.next:
    add di,16
    cmp di,mbr+510
    jb .scan
    mov ax,[endpos]
    mov dx,[endpos+2]
    sub ax,[position]
    sbb dx,[position+2]
    jc .done
    or dx,dx
    jnz .cap
    cmp ax,32768
    jbe .size
.cap:
    mov ax,32768
.size:
    cmp ax,[bestlen]
    jbe .advance
    mov [bestlen],ax
    mov ax,[position]
    mov dx,[position+2]
    mov [bestpos],ax
    mov [bestpos+2],dx
.advance:
    cmp word [bestlen],32768
    je .done
    mov di,[nearest]
    or di,di
    jz .done
    mov ax,[di+8]
    mov dx,[di+10]
    add ax,[di+12]
    adc dx,0
    mov [position],ax
    mov [position+2],dx
    jmp .again
.done:
    ret
create:
    call slot_input
    jc invalid
    cmp byte [bx+4],0
    jne invalid
    mov [entry],bx
    call find_gap
    cmp word [bestlen],113
    jb no_space
    mov dx,max_msg
    call print
    mov ax,[bestlen]
    xor dx,dx
    call decimal
    call newline
    mov dx,size_msg
    call line
    xor cx,cx
    mov cl,[input+1]
    jcxz .max
    mov si,input+2
    xor ax,ax
.parse:
    mov dl,[si]
    inc si
    sub dl,'0'
    cmp dl,9
    ja invalid
    xor dh,dh
    mov bx,10
    push dx
    mul bx
    pop dx
    add ax,dx
    cmp ax,16
    ja invalid
    loop .parse
    or ax,ax
    jz invalid
    mov cl,11
    shl ax,cl
    cmp ax,[bestlen]
    ja no_space
    jmp short .size_ok
.max:
    mov ax,[bestlen]
.size_ok:
    mov bx,[entry]
    mov [bx+12],ax
    mov ax,[bestpos]
    mov dx,[bestpos+2]
    mov [bx+8],ax
    mov [bx+10],dx
    mov byte [bx+4],1
    mov word [bx+1],0fffeh
    mov byte [bx+3],0ffh
    mov word [bx+5],0fffeh
    mov byte [bx+7],0ffh
    call slot_bit
    or [newmask],al
    mov byte [dirty],1
    jmp loop_cmd
invalid:
    mov dx,invalid_msg
    call print
    jmp loop_cmd
no_space:
    mov dx,space_msg
    call print
    jmp loop_cmd
save:
    cmp byte [dirty],0
    je quit
    cmp byte [bootunit],8
    jae protected
    mov ah,19h
    int 21h
    cmp al,8
    jae protected
    mov ax,07a0h
    mov es,ax
    cmp byte [es:5ah],0
    push cs
    pop es
    jne protected
    call validate_table
    jc invalid
    mov dx,write_msg
    call yes
    jc loop_cmd
    mov ah,0dh
    int 21h
    mov ax,07a0h
    mov es,ax
    mov byte [es:5ah],1
    mov byte [es:59h],1
    push cs
    pop es
    ; Only newly allocated VBRs are invalidated. FORMAT initializes FAT/root.
    mov byte [slot],0
.invalidate:
    call slot_bit
    test [newmask],al
    jz .next
    xor bx,bx
    mov bl,[slot]
    mov cl,4
    shl bx,cl
    mov ax,[mbr+bx+454]
    mov si,[mbr+bx+456]
    mov di,zeros
    mov cx,1
    call write_lba
    jc bad
.next:
    inc byte [slot]
    cmp byte [slot],4
    jb .invalidate
    cmp byte [replace_table],0
    je commit_mbr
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
    cmp byte [native],1
    je .report
    mov dx,cleared_msg
.report:
    call print
    jmp quit
protected:
    mov dx,protected_msg
    call print
    jmp loop_cmd
usage:
    mov dx,usage_msg
    jmp error
bad:
    mov dx,error_msg
error:
    call print
    mov ax,4c01h
    int 21h
decimal:
    push ax
    push bx
    push cx
    push dx
    push si
    mov bx,10
    xor cx,cx
.digit:
    mov si,ax
    mov ax,dx
    xor dx,dx
    div bx
    push ax
    mov ax,si
    div bx
    mov si,dx
    pop dx
    push si
    inc cx
    mov si,ax
    or si,dx
    jnz .digit
    ; CX counts stacked digits; pad before popping them.
    xor bx,bx
    mov bl,[decimal_width]
    mov byte [decimal_width],0
    sub bx,cx
    jbe .emit
.pad:
    mov dl,' '
    call putc
    dec bx
    jnz .pad
.emit:
    pop dx
    add dl,'0'
    call putc
    loop .emit
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret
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
banner_msg db 'FM-11 MS-DOS FDISK',13,10,24h
prompt db 13,10,'Command (m for help): ',24h
help_msg db '  m  print this help',13,10
    db '  p  print partition table',13,10
    db '  n  create DOS partition',13,10
    db '  d  delete partition',13,10
    db '  a  toggle active flag',13,10
    db '  o  create empty partition table',13,10
    db '  c  clear partition table',13,10
    db '  w  write table to disk and exit',13,10
    db '  q  quit without saving',13,10,24h
usage_msg db 'Usage: FDISK (no options)',13,10,24h
capacity_msg db 'Disk logical sectors: ',24h
list_msg db 'No  Drive Boot      Start Sectors  MiB',13,10,24h
space3 db '   ',24h
space7 db '       ',24h
decimal_width db 0
mib_msg db 13,10,24h
unknown_msg db 'No valid native table. Use o to create one.',13,10,24h
empty_msg db 'Replace ALL partition entries in memory (y/N)? ',24h
clear_msg db 'Clear ALL partitions and boot sector in memory (y/N)? ',24h
cleared_msg db 'Partition table cleared. RESET from floppy before HDD access.',13,10,24h
delete_msg db 'Delete partition in memory (y/N)? ',24h
slot_msg db 'Partition number (1-4): ',24h
max_msg db 'Maximum available logical sectors: ',24h
size_msg db 'Size in MiB (1-16, Enter=maximum): ',24h
invalid_msg db 'Invalid selection or table.',13,10,24h
space_msg db 'Insufficient contiguous free space.',13,10,24h
write_msg db 'WARNING: write partition changes to HDD (y/N)? ',24h
reboot_msg db 'Table written. RESET from floppy, FORMAT new partitions.',13,10,24h
protected_msg db 'Write requires FD boot/current drive and no pending reset.',13,10,24h
error_msg db 'FDISK failed. If writing started, reset and inspect disk.',13,10,24h
crlf db 13,10,24h
bootunit db 0
slot db 0
native db 0
dirty db 0
replace_table db 0
newmask db 0
active_count db 0
capacity dd 0
position dd 0
endpos dd 0
bestpos dd 0
bestlen dw 0
nearest dw 0
entry dw 0
input db 16,0,17 dup(0)
mbr_template incbin 'build/ipl_mbr.bin'
stage_template incbin 'build/ipl_hdd2.bin'
mbr times 512 db 0
zeros times 512 db 0
