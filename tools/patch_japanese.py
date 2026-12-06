"""JP-3 build-time adaptations for the official generic DOS 2.11 sources."""
from pathlib import Path

def patch_japanese(work, edit):
    edit(work/"STDSW.ASM", rb"^HIGHMEM[ \t]+EQU[^\n]*$", rb"\g<0>\nKANJI EQU TRUE")
    edit(work/"COMSW.ASM", rb"^(KANJI[ \t]+EQU[ \t]+)false\b", rb"\1TRUE")
    # DOSMES has its own switch despite including STDSW.
    edit(work/"DOSMES.ASM", rb"^KANJI[ \t]+EQU[ \t]+FALSE[ \t]*\n", b"")
    for name in ("MISC", "DIRCALL", "DEV", "XENIX", "XENIX2"):
        edit(work/(name+".ASM"), rb"^(Kanji[ \t]+equ[ \t]+)0\b", rb"\g<1>0FFFFH")
    # FCB.ASM receives STDSW through STDFCB; its own fallback stays guarded.
    for name in ("FCB", "TCODE2"):
        edit(work/(name+".ASM"), rb"^([ \t]*CMP[ \t]+AL,)0FCH\b", rb"\g<1>0EFH")
    # Direct CALL in DIRCALL lacks an external declaration in the snapshot.
    # The invoke macro declares TESTKANJ in pass two.
    edit(work/"DIRCALL.ASM", rb"^([ \t]*)CALL([ \t]+TestKanj\b)", rb"\1invoke\2", count=2)
    # Do not treat a truncated DBCS lead followed by NUL as a valid path.
    edit(work/"XENIX.ASM", rb"^([ \t]*JZ[ \t]+NOTKANJ6[^\n]*\n)([ \t]*INC[ \t]+SI)", rb"\1        CMP BYTE PTR [SI],0\n        JZ validate_malformed\n\2")
    # FCB parser must consume the entire pair even if the 8/3-byte
    # destination field is full; never parse its trail as a separator.
    edit(work/"FCB.ASM", rb"^[ \t]*JCXZ[ \t]+MUSTGETWORD[ \t]*\n", b"        JCXZ JP_SKIP_FULL\n        JMP SHORT JP_HAVE_SPACE\nJP_SKIP_FULL:\n        CALL TESTKANJ\n        JZ MUSTGETWORD\n        CMP BYTE PTR [SI],0\n        JZ MUSTGETWORD\n        INC SI\n        JMP MUSTGETWORD\nJP_HAVE_SPACE:\n")
    edit(work/"FCB.ASM", rb"^(BNDERR:[^\n]*\n)([ \t]*MOV[ \t]+BYTE PTR ES:\[DI-1\],\" \"[^\n]*\n)", rb"\1\2        CMP BYTE PTR [SI],0\n        JZ MUSTGETWORD\n        INC SI\n")
    # Avoid reading past NUL when a lead is the last input byte.
    edit(work/"FCB.ASM", rb"^([ \t]*JZ[ \t]+NOTDUAL3[^\n]*\n)([ \t]*JCXZ[ \t]+BNDERR[^\n]*\n)", rb"\1        CMP BYTE PTR [SI],0\n        JZ JP_TRUNCATED\n\2")
    edit(work/"FCB.ASM", rb"^NOTDUAL3:", b"        JMP SHORT NOTDUAL3\nJP_TRUNCATED:\n        MOV BYTE PTR ES:[DI-1],' '\n        JMP MUSTGETWORD\nNOTDUAL3:")
    # Generic line input: consume and validate a pair before storing it,
    # and erase two cells/bytes when backspacing a complete pair.
    # Template editing of DBCS is deliberately guarded until full support.
    edit(work/"STRIN.ASM", rb"^GOTCH:\n", b"GOTCH:\n        invoke TESTKANJ\n        JZ JP_SINGLE\n        JMP JP_PAIR\nJP_SINGLE:\n")
    edit(work/"STRIN.ASM", rb"^([ \t]*entry[ \t]+BACKSP[ \t]*\n)", rb"\1        CALL JP_LAST_WIDTH\n        CMP AL,2\n        JNE JP_BACK_SINGLE\n        CALL BACKUP\n        CALL BACKUP\n        JMP GETCH\nJP_BACK_SINGLE:\n")
    # Prevent byte-wise template operations from splitting Japanese
    # characters. Japanese line input starts without a reusable template.
    edit(work/"STRIN.ASM", rb"^EDITON:\n", b"EDITON:\n        CALL JP_CHECK_TEMPLATE\n")
    edit(work/"STRIN.ASM", rb"^([ \t]*MOV[ \t]+BL,DH[^\n]*\n)", rb"\1        CALL JP_CHECK_TEMPLATE\n")
    # Long jumps avoid 8086 short conditional branch range failures.
    # The helper follows the procedure, still within STDIO CODE.
    edit(work/"STRIN.ASM", rb"^\$STD_CON_STRING_INPUT[ \t]+ENDP$", rb"\g<0>" + b"\n" + (Path(__file__).resolve().parents[1]/"fm11/io/jpedit.inc").read_bytes())

def patch_sysinit(work, edit):
    edit(work/"SYSINIT.ASM", rb"^(KANJI[ \t]+EQU[ \t]+)FALSE\b", rb"\1TRUE")
    edit(work/"SYSINIT.ASM", rb"^([ \t]*CMP[ \t]+AL,)0FCH\b", rb"\g<1>0EFH")
