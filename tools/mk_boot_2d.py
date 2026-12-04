#!/usr/bin/env python3
"""Create a FAT12 2D disk with reserved boot payload and ordinary system files."""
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
def make(ipl, io, dos, command):
    if len(ipl)!=512:
        raise ValueError(f"IPL size: {len(ipl)} bytes; expected 512")
    if len(io)!=8192:
        raise ValueError(f"IO.SYS size: {len(io)} bytes; expected 8192")
    if not 0<len(dos)<=20480:
        raise ValueError(f"MSDOS.SYS size: {len(dos)} bytes; expected 1..20480")
    if ipl[510:512]!=b"\x55\xaa":
        raise ValueError("IPL boot signature missing")
    if struct.unpack_from("<HBHBHHBH",ipl,11)!=(512,1,RESERVED,2,64,640,0xf9,2):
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
    return bytes(raw)
def d88(raw):
    out=bytearray(0x2b0)
    out[:10]=b"FM11 DOS21"
    for track in range(80):
        struct.pack_into("<I",out,0x20+4*track,len(out))
        for sec in range(16):
            out.extend(struct.pack("<BBBBHBBB5sH",track//2,track%2,sec+1,1,16,0,0,0,b"\0"*5,256))
            off=(track*16+sec)*256
            out.extend(raw[off:off+256])
    struct.pack_into("<I",out,0x1c,len(out))
    return bytes(out)
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--ipl",type=Path,required=True)
    p.add_argument("--io",type=Path,required=True)
    p.add_argument("--dos",type=Path,required=True)
    p.add_argument("--command",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    raw=make(*(x.read_bytes() for x in (a.ipl,a.io,a.dos,a.command)))
    a.output.mkdir(parents=True,exist_ok=True)
    (a.output/"fm11_msdos2_2d.raw").write_bytes(raw)
    (a.output/"fm11_msdos2_2d.d88").write_bytes(d88(raw))
    print("2D FAT12 images created")
if __name__=="__main__":
    main()
