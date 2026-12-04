#!/usr/bin/env python3
"""Create native FM-11 FAT12 floppy images with reserved boot payload."""
import argparse
import struct
from pathlib import Path
SECTOR=512
TOTAL=640
RESERVED=57
FATS=2
FAT_SECTORS=2
ROOT_ENTRIES=64
ROOT_START=RESERVED+FATS*FAT_SECTORS
DATA_START=ROOT_START+4
def make(ipl, io, dos, command, hd=False):
    TOTAL, FAT_SECTORS = (1989, 6) if hd else (640, 2)
    ROOT_START = RESERVED + FATS * FAT_SECTORS
    DATA_START = ROOT_START + ROOT_ENTRIES * 32 // SECTOR
    if len(ipl)!=512:
        raise ValueError(f"IPL size: {len(ipl)} bytes; expected 512")
    if len(io)!=8192:
        raise ValueError(f"IO.SYS size: {len(io)} bytes; expected 8192")
    if not 0<len(dos)<=20480:
        raise ValueError(f"MSDOS.SYS size: {len(dos)} bytes; expected 1..20480")
    if ipl[510:512]!=b"\x55\xaa":
        raise ValueError("IPL boot signature missing")
    if struct.unpack_from("<HBHBHHBH",ipl,11)!=(512,1,RESERVED,2,64,TOTAL,0xf9,FAT_SECTORS):
        raise ValueError("IPL BPB mismatch")
    raw=bytearray(TOTAL*SECTOR)
    raw[:512]=ipl
    raw[512:512+len(io)]=io
    raw[512+len(io):512+len(io)+len(dos)]=dos
    fat=bytearray(FAT_SECTORS*SECTOR)
    fat[:3]=b"\xf9\xff\xff"
    def setfat(n,v):
        i=n+n//2
        w=int.from_bytes(fat[i:i+2],"little")
        w=(w&0x000f)|(v<<4) if n&1 else (w&0xf000)|v
        fat[i:i+2]=w.to_bytes(2,"little")
    cluster=2
    for index,(name,data,attr) in enumerate([(b"IO      SYS",io,7),(b"MSDOS   SYS",dos,7),(b"COMMAND COM",command,0x20)]):
        count=(len(data)+511)//512
        if not count or DATA_START+cluster-2+count>TOTAL:
            raise ValueError("File exceeds data area")
        start=cluster
        for j in range(count):
            setfat(cluster,0xfff if j==count-1 else cluster+1)
            off=(DATA_START+cluster-2)*SECTOR
            chunk=data[j*512:(j+1)*512]
            raw[off:off+len(chunk)]=chunk
            cluster+=1
        e=ROOT_START*SECTOR+index*32
        raw[e:e+11]=name
        raw[e+11]=attr
        struct.pack_into("<HHHI",raw,e+22,0,0x21,start,len(data))
    for j in range(FATS):
        off=(RESERVED+j*FAT_SECTORS)*SECTOR
        raw[off:off+len(fat)]=fat
    # 2HD has a 26x128-byte FM boot side outside the logical DOS disk.
    # Duplicate the IPL in logical sector zero; the payload follows it.
    if hd:
        return ipl + bytes(26*128-len(ipl)) + bytes(raw)
    return bytes(raw)
def d88(raw, hd=False):
    out=bytearray(0x2b0)
    out[:10]=b"FM11 DOS21"
    if hd:
        out[0x1b]=0x20
    tracks, sectors = (154,26) if hd else (80,16)
    off=0
    for track in range(tracks):
        struct.pack_into("<I",out,0x20+4*track,len(out))
        size=128 if hd and track==0 else 256
        for sec in range(sectors):
            out.extend(struct.pack("<BBBBHBBB5sH",track//2,track%2,sec+1,0 if size==128 else 1,sectors,0x40 if size==128 else 0,0,0,b"\0"*5,size))
            out.extend(raw[off:off+size])
            off+=size
    if off!=len(raw):
        raise ValueError("Raw image size does not match geometry")
    struct.pack_into("<I",out,0x1c,len(out))
    return bytes(out)
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--ipl",type=Path,required=True)
    p.add_argument("--io",type=Path,required=True)
    p.add_argument("--dos",type=Path,required=True)
    p.add_argument("--command",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--media", choices=("2d","2hd"), default="2d")
    a=p.parse_args()
    hd=a.media=="2hd"
    raw=make(*(x.read_bytes() for x in (a.ipl,a.io,a.dos,a.command)), hd=hd)
    a.output.mkdir(parents=True,exist_ok=True)
    (a.output/f"fm11_msdos2_{a.media}.raw").write_bytes(raw)
    (a.output/f"fm11_msdos2_{a.media}.d88").write_bytes(d88(raw,hd))
    print(f"{a.media.upper()} FAT12 images created")
if __name__=="__main__":
    main()
