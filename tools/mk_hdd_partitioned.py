#!/usr/bin/env python3
"""Build and verify native FM-11 partitioned HDD images."""
import argparse
import struct
from pathlib import Path
from mk_boot_floppy import make_volume, standard_commands
from mk_hdd_test import capacity, MODELS
from verify_images import verify_volume, require
from boot_layout import RESERVED
import hashlib

MAX=32768
MIN=113
SECTOR=512

def layout(model):
    # LBA 0 MBR, LBA 1 second stage; start first volume at LBA 16.
    remaining=capacity(model)//2-16
    pos=16
    parts=[]
    while remaining>=MIN and len(parts)<4:
        n=min(MAX,remaining)
        parts.append((pos,n))
        pos+=n
        remaining-=n
    return parts

def vbr(n):
    b=bytearray(SECTOR)
    b[:3]=bytes((0xeb,0x1e,0x90))
    b[3:11]=b"FM11H2P "
    struct.pack_into("<HBHBHHBH",b,11,512,8,73,2,128,n,0xf8,12)
    b[32:36]=bytes((0xfa,0xf4,0xeb,0xfd))
    b[510:]=b"\x55\xaa"
    return bytes(b)

def make_partitioned(model,mbr,stage,io,dos,command,active=0,utilities=(),slot_utilities=None):
    parts=layout(model)
    if not 0<=active<len(parts):
        raise ValueError("Active partition does not exist")
    if len(mbr)!=512 or len(stage)!=512 or mbr[510:]!=b"\x55\xaa" or stage[510:]!=b"\x55\xaa":
        raise ValueError("Invalid bootstrap")
    raw=bytearray(capacity(model)*256)
    raw[:512]=mbr
    raw[512:1024]=stage
    for i,(start,n) in enumerate(parts):
        # CHS fields are saturated (MDC uses linear addresses).
        entry=struct.pack("<B3sB3sII",0x80 if i==active else 0,
                          b"\xfe\xff\xff",1,b"\xfe\xff\xff",start,n)
        raw[446+i*16:462+i*16]=entry
        # Every slot is bootable, with its own dictionary configuration if requested.
        extra = () if slot_utilities is None else slot_utilities(i)
        volume=make_volume(vbr(n),io,dos,command,n,12,128,8,0xf8,
                           utilities=[*utilities,*extra])
        raw[start*512:(start+n)*512]=volume
    return raw

def verify_partitioned(raw,model,mbr,stage,files,active=0,slot_utilities=None):
    parts=layout(model)
    require(len(raw)==capacity(model)*256,"physical image length")
    require(0<=active<len(parts),"invalid active slot")
    require(raw[:446]==mbr[:446] and raw[510:512]==b"\x55\xaa","MBR bootstrap")
    require(raw[512:1024]==stage,"second-stage IPL")
    require(not any(raw[1024:16*512]),"reserved gap")
    for i in range(4):
        entry=raw[446+16*i:462+16*i]
        if i>=len(parts):
            require(entry==bytes(16),"unused partition entry")
            continue
        start,n=parts[i]
        expected=struct.pack("<B3sB3sII",0x80 if i==active else 0,
                             b"\xfe\xff\xff",1,b"\xfe\xff\xff",start,n)
        require(entry==expected,f"partition {i+1} table")
        expected_files=dict(files)
        if slot_utilities is not None:
            expected_files.update(slot_utilities(i))
        verify_volume(raw[start*512:(start+n)*512],"hdd",vbr(n),
                      expected_files,geometry=(n,12,128,8,0xf8,0))
    end=sum(n for _,n in parts)+16
    require(not any(raw[end*512:]),"unused disk tail")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model",type=lambda x:int(x,16),choices=sorted(MODELS),default=0x16)
    p.add_argument("--active",type=int,choices=range(1,5),default=1)
    p.add_argument("--system",type=Path,default=Path("build/system"))
    p.add_argument("--skk",action="store_true",help="Include full SKK-L and single-kanji dictionaries (Japanese system only)")
    p.add_argument("--verify",action="store_true",help="Read-only verification of a freshly generated image")
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    try:
        s=a.system
        utils=[(name,(s/name).read_bytes()) for name in
               ("CHKDSK.COM","SYS.COM","FORMAT.COM","FDISK.COM")]+standard_commands(s)
        core={name:(s/name).read_bytes() for name in ("IO.SYS","MSDOS.SYS","COMMAND.COM")}
        slot_utilities=None
        if a.skk:
            if s.name!="system-ja":
                raise ValueError("--skk requires --system build/system-ja")
            word=(Path("build/skk")/"SKKL.DIC").read_bytes()
            kanji=(Path("build/skk")/"KANJI.DIC").read_bytes()
            def slot_utilities(i):
                drive=chr(72+a.active)
                config=f"FEPDICT={drive}:SKK.DIC,{drive}:KANJI.DIC\r\n".encode("ascii")
                return ([("SKK.DIC",word),("KANJI.DIC",kanji)] if i==a.active-1 else [])+[("CONFIG.SYS",config)]
        mbr=Path("build/ipl_mbr.bin").read_bytes()
        stage=Path("build/ipl_hdd2.bin").read_bytes()
        files={**core,**dict(utils)}
        if a.verify:
            raw=a.output.read_bytes()
        else:
            raw=make_partitioned(a.model,mbr,stage,*core.values(),active=a.active-1,
                                 utilities=utils,slot_utilities=slot_utilities)
        verify_partitioned(raw,a.model,mbr,stage,files,active=a.active-1,
                           slot_utilities=slot_utilities)
        if not a.verify:
            with a.output.open("xb") as f:
                f.write(raw)
        for i,(start,n) in enumerate(layout(a.model)):
            print(f"{chr(73+i)}: start={start} sectors={n}"+(" active" if i==a.active-1 else ""))
        print(f"PASS {a.output}: SHA256 {hashlib.sha256(raw).hexdigest()}")
    except (OSError,ValueError,struct.error) as e:
        p.exit(1,str(e)+"\n")
if __name__=="__main__":
    main()
