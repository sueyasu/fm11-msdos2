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


def compress(data, distance_bits=12):
    """Optimal token parse for a fixed 16-bit LZSS match representation.

    DP state includes the position within the eight-token flag group.
    Search the full distance window, including overlapping matches.
    """
    data = bytes(data)
    if distance_bits not in (11,12,13):
        raise ValueError("Unsupported LZSS distance width")
    window = 1 << distance_bits
    maxlen = (1 << (16-distance_bits)) + 2
    n = len(data)
    positions = defaultdict(list)
    matches = []
    for i in range(n):
        best_len,best_dist = 0,0
        limit = min(maxlen,n-i)
        if limit >= 3:
            key = data[i:i+3]
            for p in reversed(positions[key]):
                dist = i-p
                if dist > window:
                    break
                length = 3
                while length < limit and data[p+length] == data[i+length]:
                    length += 1
                if length > best_len:
                    best_len,best_dist = length,dist
                if length == limit:
                    break
            positions[key].append(i)
        matches.append((best_len,best_dist))
    cost = [[0]*8 for _ in range(n+1)]
    choice = [[1]*8 for _ in range(n)]
    for i in range(n-1,-1,-1):
        longest,_ = matches[i]
        for bit in range(8):
            nextbit = (bit+1)&7
            best = 1+cost[i+1][nextbit]
            for length in range(3,longest+1):
                candidate = 2+cost[i+length][nextbit]
                if candidate <= best:
                    best = candidate
                    choice[i][bit] = length
            cost[i][bit] = best+(bit==0)
    out = bytearray()
    i = 0
    while i<n:
        flagpos = len(out)
        out.append(0)
        for bit in range(8):
            if i==n:
                break
            length = choice[i][bit]
            if length==1:
                out.append(data[i])
            else:
                out[flagpos] |= 1<<bit
                word = ((length-3)<<distance_bits)|(matches[i][1]-1)
                out.extend(word.to_bytes(2,"little"))
            i += length
    assert len(out)==cost[0][0]
    return bytes(out)


def best_pack(data):
    """Pick the smallest of three bit allocations; decoder is specialized."""
    return min(((compress(data,bits),bits) for bits in (11,12,13)),
               key=lambda item:len(item[0]))


def decompress(packed, size, distance_bits=12):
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
                distance = (word&((1<<distance_bits)-1))+1
                n = (word>>distance_bits)+3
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
