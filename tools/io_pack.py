"""Boot-only LZSS packing for the fixed 8 KiB FM-11 IO.SYS image."""
from collections import defaultdict
import re

DRIVER_SEG = 0x0400
SCRATCH_SEG = 0x0B00
BOOT_WORK_SEG = 0x0E00
DRIVER_LIMIT = 0x1800
IMAGE_LIMIT = (BOOT_WORK_SEG-SCRATCH_SEG)*16


def linked_split(report):
    """Return paragraph-aligned start of the transient SYSINIT segment."""
    rows = {}
    for start, stop, length, name, cls in re.findall(
        r"(?im)^\s*([0-9a-f]+)H\s+([0-9a-f]+)H\s+([0-9a-f]+)H\s+(\w+)\s+(\w+)\s*$", report
    ):
        start, stop, length = (int(s,16) for s in (start,stop,length))
        if start+length != stop+1 or name.upper() in rows:
            raise ValueError("Invalid IO linker segment table")
        rows[name.upper()] = (start,length,cls.upper())
    if set(rows) != {"CODE","SYSINITSEG"}:
        raise ValueError("Unexpected IO linker segments")
    start,length,cls = rows["CODE"]
    split,init_length,init_cls = rows["SYSINITSEG"]
    if (start or cls!="BIOS" or init_cls!="SYSTEM_INIT" or not length
            or not init_length or split!=((length+15)&~15)):
        raise ValueError("Unexpected driver/SYSINIT alignment")
    return split


def compress(data):
    """LSB-first flag byte; 0=literal, 1=LE word (length-3:5, distance-1:11)."""
    data = bytes(data)
    positions = defaultdict(list)
    out = bytearray()
    i = 0
    while i < len(data):
        flagpos = len(out)
        out.append(0)
        for bit in range(8):
            if i == len(data):
                break
            best_len,best_dist = 0,0
            limit = min(34,len(data)-i)
            if limit >= 3:
                for p in reversed(positions[data[i:i+3]]):
                    dist = i-p
                    if dist > 2048:
                        break
                    n = 3
                    while n < limit and data[p+n] == data[i+n]:
                        n += 1
                    if n > best_len:
                        best_len,best_dist = n,dist
                    if n == limit:
                        break
            if best_len >= 3:
                out[flagpos] |= 1<<bit
                word = ((best_len-3)<<11)|(best_dist-1)
                out.extend(word.to_bytes(2,"little"))
                count = best_len
            else:
                out.append(data[i])
                count = 1
            for p in range(i,i+count):
                if p+3 <= len(data):
                    positions[data[p:p+3]].append(p)
            i += count
    return bytes(out)


def decompress(packed, size):
    """Independent host decoder; reject malformed or oversized streams."""
    out = bytearray()
    i = 0
    while len(out)<size:
        if i>=len(packed):
            raise ValueError("Truncated IO flags")
        flags = packed[i]
        i += 1
        for bit in range(8):
            if len(out)==size:
                break
            if flags&(1<<bit):
                if i+2>len(packed):
                    raise ValueError("Truncated IO match")
                word = int.from_bytes(packed[i:i+2],"little")
                i += 2
                distance = (word&2047)+1
                n = (word>>11)+3
                if distance>len(out) or len(out)+n>size:
                    raise ValueError("Invalid IO match")
                for _ in range(n):
                    out.append(out[-distance])
            else:
                if i>=len(packed):
                    raise ValueError("Truncated IO literal")
                out.append(packed[i])
                i += 1
    if i!=len(packed) or len(out)!=size:
        raise ValueError("Incorrect IO packed extent")
    return bytes(out)
