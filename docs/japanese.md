# Japanese support: scope and JP-1 investigation

## Scope

Support MS-DOS 2.11 standard APIs and a documented ANSI console subset.
Do not implement undocumented Fujitsu DOS extensions, PC-98/IBM BIOS,
DOS/V-specific interfaces, direct foreign VRAM access or DOS 3+ APIs
merely to run an application. Keep the existing English build working.
Use Shift-JIS compatible with available FM-11 JIS fonts, not full CP932.

## JP-1 source review

Reviewed fm11-msdos2 d5f89d8 and fm11-emulator f7a5e51.
No guest execution or original-ROM binary inspection in this stage.

Compatible display firmware (roms/compatible/display6809.asm):
- 37h, mailbox +3=FFh enables Shift-JIS; other values disable it.
  Clears pending lead; +4/+5 auxiliary semantics incomplete.
- 12h and 03h share stream output, preserve pending lead across calls.
  Lead 81..9F/E0..EF, trail 40..FC except 7F; convert to JIS and
  use existing font selector. At 80 columns consume two cells, wrap
  before drawing if only one remains. 40 columns consume one cell.
- 34h directly draws JIS glyph with stationary cursor, not a drop-in
  substitute for stream output. Early-ROM fallback needs explicit
  cursor movement and scrolling, and should not be claimed yet.
- 24h display status; 0Ah console parameters; 0E/0F flag operations.
  Flag 6 hardware text scroll without flag 14 graphics coupling
  leaves graphics stationary. Use coupled scroll for Japanese console.
- Native parser handles ESC G, ESC =, ESC ., ESC T/Y/* and tab commands,
  not ANSI CSI. Preserve native subsystem protocol for other OSes.
- JIS78 font coverage and installed level-2 ROM limit displayed glyphs.
  Do not claim CP932 vendor extensions or modern JIS repertoire.
- Current compatibility notes and tests document partial stock ABI
  coverage. Original ROM command inventory:
  https://haserin09.la.coocan.jp/fm1116rom.html (37h added in later models).

DOS transport:
CHWRITE -> HWOUT 0580:0008 -> local_out -> local_subcall(12h).
One-byte writes already work with persistent ROM stream state.
SUBCALL 0580:0041 accepts AL=command, AH=parameter; existing helper
has command-specific payloads, so do not assume arbitrary mailbox
arguments or return fields are accessible through that ABI.
Check CF and mailbox status (FC80) for 37h, not CF alone.
Existing RE_INIT IRQ setup is independent; initialize output before
DOS banner if feasible, otherwise document which output precedes it.
Do not change fixed hardware entry offsets or 8192-byte IO.SYS layout.

## DBCS review

Official source switches found in MSCODE, DOSMES, MISC, DIRCALL, DEV,
XENIX; COMMAND uses COMSW with KANJI=FALSE and IBMJAPAN=FALSE.
CPARSE, TCODE, TCODE2, TCODE4, TCODE5 contain conditional paths.
TCODE2 TESTKANJ recognizes 81..9F/E0..FC (ZF clear for lead).
Kernel DIRCALL/XENIX reference TESTKANJ; kernel definition not yet
established. Check link and add a kernel-local routine if missing.
DOSMES has Japan country table 81. MISC/DEV/XENIX implement E5/05
directory-name handling. Do not conflate that with full DBCS validation.
EDLIN/EDLPROC contain separate KANJI switches and TESTKANJ.
Review remaining utilities individually; current binaries are not
verified as Japanese-aware. STRIN and reconstructed IO require review
for character-width editing/echo. Test 95 5C (表), trail ASCII lowercase,
8.3 byte limits, dangling leads, E5 initial bytes, wildcard/path
handling, rename, delete, directory traversal and redirection.
Keep IBMJAPAN disabled; no foreign BIOS dependencies.

## ANSI and input design

ANSI parser belongs in DOS CON output, not common firmware and not
AUX or redirected disk output. Preserve state across device requests.
Track DBCS pairs before interpreting controls; define bounded parameter
count/value and malformed-sequence recovery. Translate cursor position,
relative movement, erase and attributes to verified native commands.
Query actual console position where needed; do not assume DOS CARPOS
matches screen cursor after ANSI. Start with CSI A/B/C/D/H/f/J/K/m/s/u,
then 6n only after reply FIFO semantics are defined. Document unsupported
SGR/erase/mode operations rather than claim full ANSI.SYS compatibility.
Preserve CR/LF/BS/TAB and Ctrl-C/Ctrl-S behavior. Native ESC G used for
boot attributes must not conflict with ANSI state.

SDL_TEXTINPUT currently filters to ASCII 20..7E. DOS IRQ3 receives
normal events from FD20/22/21 and enqueues one byte; polling fallback
uses INKEY2. Host IME needs opt-in guest delivery, strict Unicode to
supported Shift-JIS conversion, complete-character queue admission,
backpressure and suppression of IME-consumed keys. Do not send
arbitrary Shift-JIS bytes through cooked keyboard mapping without
checking preservation. AUX remains transparent bytes, useful for tests.
Stock Japanese input extensions not fully verified; no dependence on
undocumented conversion API. Native FEP is a later optional project.

## Next stages

JP-2: Japanese console output, 80x25/400-line, enable 37h and coupled
scroll using verified native interface; stock and compatible ROM tests.
Build a small TYPE fixture and COM test for split writes, mixed ASCII,
kana, JIS glyphs, wrap, overwrite, clear and scroll. Keep English
behavior. Unsupported 37h must fail visibly or fall back explicitly.
JP-3: separate Japanese build outputs, DBCS kernel and COMMAND,
country/filename/editing tests. Ensure fixed IPL and resident size bounds.
JP-4: host IME input and byte-preserving FIFO tests.
JP-5: ANSI subset and Japanese-aware external utilities; standard DOS
API applications only. Test ANSI sequences split across writes and
interleaved with SJIS; preserve redirection. 
JP-6: optional native kana/kanji FEP, no proprietary API emulation.
JP-7: validate portable applications, not foreign machine APIs.

JP-1 is a source investigation, not implementation or guest acceptance.
