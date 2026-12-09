"""Common FM-11 system layout v4 (English, Japanese, diagnostics)."""
DRIVER_SEG = 0x0400
HW_SEG = 0x07a0
DOS_SEG = 0x0840
DRIVER_LIMIT = (HW_SEG-DRIVER_SEG)*16
HARDWARE_LIMIT = (DOS_SEG-HW_SEG)*16
IO_SIZE = DRIVER_LIMIT+HARDWARE_LIMIT
DOS_LIMIT = 19*1024
RESERVED = 1+(IO_SIZE+DOS_LIMIT)//512
LOAD_END = DOS_SEG*16+DOS_LIMIT

def dictionary_cache_paragraphs(ram_end):
    """Mirror Japanese HWINIT, in 16-byte paragraphs."""
    if ram_end >= 0xf000:
        return 0x800
    if ram_end >= 0x8000:
        return 0x400
    if ram_end >= 0x4000:
        return 0x200
    return 0x40
