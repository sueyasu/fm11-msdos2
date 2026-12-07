; JP-7 portable application compatibility probe.
; NASM -f bin. Run in writable working directory with JP7*.TMP absent.
; DOS 2.11 only: no BIOS, no undocumented OEM APIs.
cpu 8086
bits 16
org 100h
start:
    push cs
    pop ds
    push cs
    pop es
    ; Release surplus COM allocation, keep a private stack.
    cli
    mov sp,stack_top
    sti
    mov bx,(stack_top-$+100h+15) / 16
    mov ah,4ah
    int 21h
    jnc version
    jmp fail
version:
    mov ah,30h
    int 21h
    cmp ax,0b02h
    je memory
    jmp fail
memory:
    mov byte [stage],2
    mov bx,16
    mov ah,48h
    int 21h
    jnc memory_ok
    jmp fail
memory_ok:
    mov es,ax
    mov word [es:0],0a55ah
    cmp word [es:0],0a55ah
    je memory_free
    jmp fail
memory_free:
    mov ah,49h
    int 21h
    push cs
    pop es
    jnc create
    jmp fail
create:
    mov byte [stage],3
    ; Never truncate an existing file: first check both names.
    mov dx,name1
    call absent
    jnc jp7_ok1
    jmp near fail
jp7_ok1:
    mov dx,name2
    call absent
    jnc jp7_ok2
    jmp near fail
jp7_ok2:
    mov dx,name1
    xor cx,cx
    mov ah,3ch
    int 21h
    jnc jp7_ok3
    jmp near fail
jp7_ok3:
    mov [handle],ax
    mov byte [owned],1
    mov bx,ax
    mov dx,data
    mov cx,data_end-data
    mov ah,40h
    int 21h
    jnc jp7_ok4
    jmp near fail
jp7_ok4:
    cmp ax,cx
    je jp7_ok5
    jmp near fail
jp7_ok5:
    mov byte [stage],4
    ; Duplicate shares file position. Seek using duplicate; read original.
    mov ah,45h
    int 21h
    jnc jp7_ok6
    jmp near fail
jp7_ok6:
    mov [duplicate],ax
    mov bx,ax
    mov ax,4200h
    xor cx,cx
    xor dx,dx
    int 21h
    jnc jp7_ok7
    jmp near fail
jp7_ok7:
    or ax,dx
    jz jp7_ok8
    jmp near fail
jp7_ok8:
    mov bx,[handle]
    mov dx,readback
    mov cx,data_end-data
    mov ah,3fh
    int 21h
    jnc jp7_ok9
    jmp near fail
jp7_ok9:
    cmp ax,cx
    je jp7_ok10
    jmp near fail
jp7_ok10:
    mov si,data
    mov di,readback
    cld
    repe cmpsb
    je jp7_ok11
    jmp near fail
jp7_ok11:
close_files:
    mov bx,[duplicate]
    mov ah,3eh
    int 21h
    jnc jp7_ok12
    jmp near fail
jp7_ok12:
    mov word [duplicate],-1
    mov bx,[handle]
    mov ah,3eh
    int 21h
    jnc jp7_ok13
    jmp near fail
jp7_ok13:
    mov word [handle],-1
    mov byte [stage],5
    mov dx,name1
    mov di,name2
    mov ah,56h
    int 21h
    jnc jp7_ok14
    jmp near fail
jp7_ok14:
    mov byte [owned],2
    mov dx,dta
    mov ah,1ah
    int 21h
    mov dx,pattern
    xor cx,cx
    mov ah,4eh
    int 21h
    jnc jp7_ok15
    jmp near fail
jp7_ok15:
    cmp word [dta+26],data_end-data
    je jp7_ok16
    jmp near fail
jp7_ok16:
    cmp word [dta+28],0
    je jp7_ok17
    jmp near fail
jp7_ok17:
    mov si,name2
    mov di,dta+30
    mov cx,name2_end-name2
    repe cmpsb
    je jp7_ok18
    jmp near fail
jp7_ok18:
    ; Exact wildcard has no other match.
    mov ah,4fh
    int 21h
    jc jp7_ok19
    jmp near fail
jp7_ok19:
    cmp ax,18
    je jp7_ok20
    jmp near fail
jp7_ok20:
    mov dx,name2
    mov ah,41h
    int 21h
    jnc jp7_ok21
    jmp near fail
jp7_ok21:
    mov byte [owned],0
    mov byte [stage],6
    ; Country and date/time via documented DOS calls.
    mov ax,3800h
    mov dx,country
    int 21h
    jnc jp7_ok22
    jmp near fail
jp7_ok22:
    cmp ax,81
    je jp7_ok23
    jmp near fail
jp7_ok23:
    mov ah,2ah
    int 21h
    cmp dh,1
    jae jp7_ok24
    jmp near fail
jp7_ok24:
    cmp dh,12
    jbe jp7_ok25
    jmp near fail
jp7_ok25:
    cmp dl,1
    jae jp7_ok26
    jmp near fail
jp7_ok26:
    cmp dl,31
    jbe jp7_ok27
    jmp near fail
jp7_ok27:
    mov ah,2ch
    int 21h
    cmp ch,23
    jbe jp7_ok28
    jmp near fail
jp7_ok28:
    cmp cl,59
    jbe jp7_ok29
    jmp near fail
jp7_ok29:
    cmp dh,59
    jbe jp7_ok30
    jmp near fail
jp7_ok30:
    mov dx,passmsg
    mov ah,9
    int 21h
    mov ax,4c00h
    int 21h

; AX=3d00h fails with file-not-found only; other errors are fatal.
absent:
    mov ax,3d00h
    int 21h
    jc .missing
    mov bx,ax
    mov ah,3eh
    int 21h
    stc
    ret
.missing:
    cmp ax,2
    jne .bad
    clc
    ret
.bad:
    stc
    ret
fail:
    mov bx,[duplicate]
    cmp bx,-1
    je .original
    mov ah,3eh
    int 21h
.original:
    mov bx,[handle]
    cmp bx,-1
    je .remove
    mov ah,3eh
    int 21h
.remove:
    mov al,[owned]
    or al,al
    jz .report
    mov dx,name1
    cmp al,1
    je .delete
    mov dx,name2
.delete:
    mov ah,41h
    int 21h
.report:
    mov dx,failmsg
    mov ah,9
    int 21h
    mov dl,[stage]
    add dl,'0'
    mov ah,2
    int 21h
    mov dx,newline
    mov ah,9
    int 21h
    mov al,[stage]
    mov ah,4ch
    int 21h
stage db 1
owned db 0
handle dw -1
duplicate dw -1
name1 db 'J7',95h,5ch,'.TMP',0
name2 db 'J7',83h,61h,'.TMP',0
name2_end:
pattern db 'J7',83h,61h,'.TM?',0
data db 'ASCII ',95h,5ch,83h,61h,13,10
data_end:
readback times data_end-data db 0
dta times 43 db 0
country times 32 db 0
passmsg db 'JP-7 PORTABLE API PASS',13,10,'$'
failmsg db 'JP-7 PORTABLE API FAIL stage ','$'
newline db 13,10,'$'
times 256 db 0
stack_top:
