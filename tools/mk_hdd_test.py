#!/usr/bin/env python3
"""Generate and verify disposable FM-11 HDD-1 raw transport fixtures."""
import argparse
import struct
from pathlib import Path

MODELS = {4:(157,4), 5:(157,6), 8:(315,2), 9:(315,4),
          10:(315,6), 12:(315,8), 20:(747,4), 21:(747,7), 22:(747,11)}
MAGIC = b"FM11-HDD1-TEST!!"

def targets(n):
    runs = [(2,2),(n-16,16)]
    if n > 65536:
        runs += [(65532,8),(65544,2)]
    return {i for start,count in runs for i in range(start,start+count)}

def record(lba, changed=False):
    value = lba ^ (0xffffffff if changed else 0)
    data = struct.pack("<I",value)*64
    return MAGIC+data[len(MAGIC):] if lba == 0 else data

def capacity(model):
    c,h = MODELS[model]
    return c*h*32

def create(path,model):
    n=capacity(model)
    with path.open("xb") as f:
        for i in range(n):
            f.write(record(i))

def verify(path,model,written):
    n=capacity(model)
    changed=targets(n) if written else set()
    with path.open("rb") as f:
        for i in range(n):
            if f.read(256)!=record(i,i in changed):
                raise ValueError(f"Mismatch at physical LBA {i:08X}")
        if f.read(1):
            raise ValueError("Trailing bytes")
    return n

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=["create","verify"])
    p.add_argument("model",type=lambda x:int(x,16),choices=sorted(MODELS),
                   help="MDC model code (hex), e.g. 09, 0c, 15, 16")
    p.add_argument("image",type=Path)
    p.add_argument("--written",action="store_true",help="verify after HDDTEST /RW")
    a=p.parse_args()
    try:
        if a.action=="create":
            if a.written:p.error("--written is for verify only")
            create(a.image,a.model)
            print(f"Created {a.image}: {capacity(a.model)*256} bytes")
        else:
            n=verify(a.image,a.model,a.written)
            print(f"HDD fixture verification PASS: {n} records")
    except (OSError,ValueError) as e:
        p.exit(1,f"{e}\n")

if __name__=="__main__":
    main()
