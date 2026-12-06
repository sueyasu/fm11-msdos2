; JP-3 test with standard DOS 2.x handle APIs only.
cpu 8086
bits 16
org 100h
    push cs
    pop ds
    push cs
    pop es
    mov ax,3800h
    mov dx,country
    int 21h
    jc fail
    cmp ax,81
    jne fail
    cmp word [country],2
    jne fail
    mov ah,3ch
    xor cx,cx
    mov dx,name1
    int 21h
    jc fail
    mov bx,ax
    mov ah,40h
    mov cx,payload_end-payload
    mov dx,payload
    int 21h
    jc close_fail
    cmp ax,cx
    jne close_fail
    mov ah,3eh
    int 21h
    jc fail
    mov ax,3d00h
    mov dx,name1
    int 21h
    jc fail
    mov bx,ax
    mov ah,3fh
    mov cx,payload_end-payload
    mov dx,readbuf
    int 21h
    jc close_fail
    cmp ax,cx
    jne close_fail
    mov si,payload
    mov di,readbuf
    cld
    repe cmpsb
    jne close_fail
    mov ah,3eh
    int 21h
    jc fail
    mov ah,56h
    mov dx,name1
    mov di,name2
    int 21h
    jc fail
    mov ah,41h
    mov dx,name2
    int 21h
    jc fail
    mov dx,success
    mov ah,9
    int 21h
    mov ax,4c00h
    int 21h
close_fail:
    mov ah,3eh
    int 21h
fail:
    mov dx,failure
    mov ah,9
    int 21h
    mov ax,4c01h
    int 21h
; 95 5C = JIS character whose trail is backslash; 83 61 has
; a lower-case ASCII trail which must not be uppercased.
name1 db 'JP',95h,5ch,83h,61h,'.TST',0
; E5 first byte must be stored as 05 in a directory entry.
name2 db 0e5h,40h,95h,5ch,'.TST',0
payload db 'JP-3 data',13,10
payload_end:
readbuf times payload_end-payload db 0
country times 32 db 0
success db 'JP-3 API PASS',13,10,'$'
failure db 'JP-3 API FAIL',13,10,'$'
