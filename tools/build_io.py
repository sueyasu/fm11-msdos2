#!/usr/bin/env python3
"""Link the FM-11 OEM driver and SYSINIT, relocate MZ at 0400h, append hardware."""
import argparse
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
from build_core import ROOT, WORK, OUT, clean, write_text, validate_link_map, edit
from patch_japanese import patch_sysinit
from gen_romaji import generate
from io_pack import (DRIVER_SEG, SCRATCH_SEG, BOOT_WORK_SEG, DRIVER_LIMIT,
                     IMAGE_LIMIT, linked_split, best_pack, decompress)

def relocate(raw, segment, sysinit_start=None):
    if len(raw)<28 or raw[:2]!=b"MZ":
        raise ValueError("Invalid IO.EXE")
    last,pages,count,paras,_,_,_,_,_,ip,cs,table=struct.unpack_from("<12H",raw,2)
    end=(pages-1)*512+(last or 512)
    if cs or ip or end>len(raw) or paras*16>=end or table+count*4>paras*16:
        raise ValueError("Unexpected IO.EXE layout")
    image=bytearray(raw[paras*16:end])
    for i in range(count):
        off,seg=struct.unpack_from("<HH",raw,table+i*4)
        addr=seg*16+off
        if addr+2>len(image):
            raise ValueError("Invalid relocation")
        value=struct.unpack_from("<H",image,addr)[0]
        if sysinit_start is not None:
            # MZ segment fixups refer to either resident CODE (base 0)
            # or transient SYSINITSEG. Preserve the former ABI; point the
            # latter at its expanded scratch copy, not at hardware RAM.
            if value == sysinit_start//16:
                value += SCRATCH_SEG
            elif value == 0:
                value += segment
            else:
                raise ValueError(f"Unexpected IO segment fixup {value:04x} at {addr:04x}")
        else:
            value += segment
        struct.pack_into("<H",image,addr,value&65535)
    return image

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--nasm",default="nasm")
    p.add_argument("--dosbox",default="dosbox")
    p.add_argument("--diagnostics", action="store_true")
    p.add_argument("--japanese", action="store_true")
    a=p.parse_args()
    work = ROOT/"build/core-ja" if a.japanese else WORK
    system = ROOT/"build/system-ja" if a.japanese else OUT
    if not (work/"MASM.EXE").exists() or not (system/"MSDOS.SYS").exists():
        raise SystemExit("Run make core first")
    if a.diagnostics and a.japanese:
        p.error("diagnostics and Japanese builds are separate")
    output = ROOT/"build"/("system-ja" if a.japanese else "system-diag") if (a.japanese or a.diagnostics) else OUT
    (output/"IO.SYS").unlink(missing_ok=True)
    # Build in a separate directory: STDIO uses IO.ASM in core.
    dest=ROOT/"build"/("io-ja" if a.japanese else "io-diag" if a.diagnostics else "io")
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    for name in ("MASM.EXE","LINK.EXE","DOSSYM.ASM","DOSMAC.ASM","DEVSYM.ASM"):
        shutil.copyfile(work/name,dest/name)
    driver = (b"DIAGNOSTICS EQU 1\n" if a.diagnostics else b"DIAGNOSTICS EQU 0\n")
    driver += b"JAPANESE EQU 1\n" if a.japanese else b"JAPANESE EQU 0\n"
    write_text(dest/"FM11IO.ASM",driver+clean((ROOT/"fm11/io/driver.asm").read_bytes()))
    write_text(dest/"CLOCK.INC",clean((ROOT/"fm11/io/clock.inc").read_bytes()))
    if a.japanese:
        write_text(dest/"JPCON.INC",clean((ROOT/"fm11/io/jpcon.inc").read_bytes()))
        write_text(dest/"FEP.INC",clean((ROOT/"fm11/io/fep.inc").read_bytes()))
        write_text(dest/"FEPSCR.INC",clean((ROOT/"fm11/io/fepscr.inc").read_bytes()))
        write_text(dest/"ROMAJI.INC",generate())
    write_text(dest/"SYSINIT.ASM",clean((ROOT/"upstream/source/SYSINIT.ASM").read_bytes()))
    if a.japanese:
        patch_sysinit(dest, edit)
    # SYSIMES from the public 2.0 snapshot lacks the 2.11 message symbols.
    messages=b"""SYSINITSEG SEGMENT PUBLIC 'SYSTEM_INIT'
PUBLIC BADOPM,CRLFM,BADCOM,BADSIZ_PRE,BADSIZ_POST,BADLD_PRE,BADLD_POST,BADCOUNTRY,SYSSIZE
BADOPM DB 13,10,'Unrecognized command in CONFIG.SYS'
CRLFM DB 13,10,'$'
BADCOM DB 'Command Interpreter',0
BADSIZ_PRE DB 13,10,'Sector size too large in file $'
BADSIZ_POST DB 13,10,'$'
BADLD_PRE DB 13,10,'Bad or missing $'
BADLD_POST DB 13,10,'$'
BADCOUNTRY DB 13,10,'Invalid country code',13,10,'$'
SYSSIZE LABEL BYTE
SYSINITSEG ENDS
END
"""
    write_text(dest/"SYSIMES.ASM",messages)
    batch=["@echo off"]
    for name in ("FM11IO","SYSINIT","SYSIMES"):
        batch += [f"MASM {name}.ASM,{name}.OBJ,{name}.LST,NUL > {name}.LOG","if errorlevel 1 goto fail"]
    batch += ["LINK FM11IO+SYSINIT+SYSIMES,IO.EXE,IO.MAP; > LINK.LOG",
              "if errorlevel 1 goto fail","if not exist IO.EXE goto fail",
              "if not exist IO.MAP goto fail",
              "echo OK>SUCCESS.TXT","goto done",":fail","echo FAIL>FAILED.TXT",":done","exit"]
    write_text(dest/"BUILD.BAT",("\n".join(batch)+"\n").encode("ascii"))
    cmd=[a.dosbox,"-c",f'mount c "{dest}"',"-c","c:","-c","BUILD.BAT","-c","exit"]
    if not os.environ.get("DISPLAY"):
        cmd=["xvfb-run","-a"]+cmd
    subprocess.run(cmd,check=True,timeout=300,env=dict(os.environ,SDL_AUDIODRIVER="dummy"))
    for f in sorted(dest.glob("*.LOG")):
        print(f"--- {f.name} ---\n{f.read_bytes().decode('cp437',errors='replace')}")
    if (dest/"IO.MAP").exists():
        validate_link_map(dest/"IO.MAP")
    if not (dest/"SUCCESS.TXT").exists() or (dest/"FAILED.TXT").exists():
        raise SystemExit(f"IO.SYS build failed; see {dest}/*.LOG")
    validate_link_map(dest/"IO.MAP")
    split = None
    if a.japanese:
        split = linked_split((dest/"IO.MAP").read_bytes().decode("cp437",errors="replace"))
    img=relocate((dest/"IO.EXE").read_bytes(),DRIVER_SEG,split)
    # Fixed driver entry 0400:0003 must be a near JMP, not an accidental short jump.
    if len(img) < 6 or img[0] != 0xe9 or img[3] != 0xe9:
        raise SystemExit('Invalid FM-11 driver wait gateway layout')
    nasm_flags = ["-D", "JAPANESE=1"] if a.japanese else []
    subprocess.run([a.nasm,"-f","bin",*nasm_flags,str(ROOT/"fm11/io/hardware.asm"),"-o",str(dest/"hardware.bin")],check=True,cwd=ROOT)
    hw=(dest/"hardware.bin").read_bytes()
    if len(hw)>0x800:
        raise SystemExit("Hardware transport exceeds reserved slot")
    if a.japanese:
        if not 0 < split <= DRIVER_LIMIT or not split < len(img):
            raise SystemExit(f"IO.SYS resident limit: {split} / {len(img)} bytes")
        # Include hardware in the stream, but keep its physical ABI.
        linked_size = len(img)
        expanded = bytes(img)+hw
        if len(expanded)>IMAGE_LIMIT:
            raise SystemExit(f"IO.SYS scratch limit: {len(expanded)} bytes")
        packed,bits = best_pack(expanded)
        if decompress(packed,len(expanded),bits) != expanded:
            raise SystemExit("IO.SYS compression round trip failed")
        definitions = {
            "DRIVER_SEG": DRIVER_SEG, "SCRATCH_SEG": SCRATCH_SEG,
            "BOOT_WORK_SEG": BOOT_WORK_SEG, "RESIDENT_SIZE": split,
            "IMAGE_SIZE": len(expanded), "PACKED_SIZE": len(packed),
            "LINKED_SIZE": linked_size, "HARDWARE_SIZE": len(hw),
            "DISTANCE_BITS": bits,
        }
        flags = [arg for key,value in definitions.items() for arg in ("-D",f"{key}={value}")]
        subprocess.run([a.nasm,"-f","bin",*flags,str(ROOT/"fm11/io/unpack.asm"),
                        "-o",str(dest/"unpack.bin")],check=True,cwd=ROOT)
        stub = (dest/"unpack.bin").read_bytes()
        print(f"IO.SYS resident={split}, transient={linked_size-split}, "
              f"hardware={len(hw)}, packed={len(packed)}, bootstrap={len(stub)}, "
              f"distance_bits={bits}, free={8192-len(stub)-len(packed)} bytes")
        if len(stub)>512 or len(stub)+len(packed)>8192:
            raise SystemExit(f"IO.SYS total packing exceeds 8192: {len(stub)+len(packed)} bytes")
        img = bytearray(stub+packed)
    else:
        if len(img)>DRIVER_LIMIT:
            raise SystemExit(f"IO.SYS driver/SYSINIT exceeds 0x1800: {len(img)}")
        img.extend(bytes(0x1800-len(img)))
        img.extend(hw)
    img.extend(bytes(0x2000-len(img)))
    output.mkdir(parents=True, exist_ok=True)
    (output/"IO.SYS").write_bytes(img)
    print(f"{output/'IO.SYS'}: {len(img)} bytes")

if __name__=="__main__":
    main()
