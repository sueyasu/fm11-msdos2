#!/usr/bin/env python3
"""Build native FM-11 partitioned HDD images (HDD-2 development fixtures)."""
import argparse
import struct
from pathlib import Path
from mk_boot_floppy import make_volume, standard_commands
from mk_hdd_test import capacity, MODELS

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

def make_partitioned(model,mbr,stage,io,dos,command,active=0,utilities=()):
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
        # All slots are independently valid system volumes for boot tests.
        volume=make_volume(vbr(n),io,dos,command,n,12,128,8,0xf8,
                           utilities=utilities)
        raw[start*512:(start+n)*512]=volume
    return raw

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model",type=lambda x:int(x,16),choices=sorted(MODELS),default=0x16)
    p.add_argument("--active",type=int,choices=range(1,5),default=1)
    p.add_argument("--system",type=Path,default=Path("build/system"))
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    try:
        s=a.system
        utils=[("CHKDSK.COM",(s/"CHKDSK.COM").read_bytes())]+standard_commands(s)
        for name in ("KANJI.DIC","SKK.DIC"):
            if (s/name).is_file():
                utils.append((name,(s/name).read_bytes()))
        raw=make_partitioned(a.model,Path("build/ipl_mbr.bin").read_bytes(),
                             Path("build/ipl_hdd2.bin").read_bytes(),
                             *((s/name).read_bytes() for name in ("IO.SYS","MSDOS.SYS","COMMAND.COM")),
                             active=a.active-1,utilities=utils)
        with a.output.open("xb") as f:
            f.write(raw)
        for i,(start,n) in enumerate(layout(a.model)):
            print(f"{chr(73+i)}: start={start} sectors={n}"+(" active" if i==a.active-1 else ""))
    except (OSError,ValueError) as e:
        p.exit(1,str(e)+"\n")
if __name__=="__main__":
    main()
