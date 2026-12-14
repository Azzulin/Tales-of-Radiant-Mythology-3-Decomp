# decomp/: building the EBOOT from assembly

**Milestone M0 reached (11/12/2026).** The build turns the disassembly into an ELF that is
byte-identical to `base/EBOOT.elf` (SHA-256 `d87163b5…`).

From here on, every change (a function rewritten in C, a new name, a finer split) must keep this
check passing. The problems met on the way and the facts about the ELF format are recorded as P-104
in [`docs/FINDINGS.md`](../docs/FINDINGS.md).

**Phase 3 has started.** The build already contains **42 functions written in C/C++, in 33 files**,
compiled by Sony's toolchain, and the binary is still identical:
- 27 game functions in 17 C++ files under `src/unknown/`, including `float` code, static constructors
  and out-of-line inline functions (COMDAT copies);
- 15 whole LibTomCrypt objects under `src/lib/libtomcrypt/`, the library's own source, unchanged, plus
  one LibTomCrypt file that holds only data (`crypt_cipher_descriptor.c`).

Files can own data (`.rodata`, `.data`, `.bss`), use `float` constants, have static constructors, emit
COMDAT copies (inline functions, vtables), or hold only data.
`objdiff` compares each C/C++ file against the original, function by function.

Packages: [T-50](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/issues/33) (`splat`
configuration), [T-51](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/issues/34)
(build), [T-52](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/issues/35) (check),
[T-53](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/issues/36) (`objdiff`),
[T-61](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/issues/39) (data per file),
[T-62](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/issues/41) (floats, static constructors),
[T-63](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/issues/43) (COMDAT, data-only files).

## Requirements (Linux or WSL)

- `base/` prepared by `tools/prepare_base.py` (see the main [README](../README.md)).
- Python 3 with `splat64` (tested: splat64 0.50.1, spimdisasm 1.43.0, rabbitizer 1.16.2). The
  `pip install` line is in [CONTRIBUTING.md](../CONTRIBUTING.md).
- MIPS binutils that know the Allegrex: `mipsel-linux-gnu-as`, `-ld` and `-objcopy` **2.41 or newer**.
  On Ubuntu this is the package `binutils-mipsel-linux-gnu`; 2.45 is tested.
- `ninja`.
- For C/C++: Sony's psp-gcc 1.7.1 and the assembler of psp-gcc 1.3.1 in `~/rm3-toolchain/`, as in
  [CONTRIBUTING.md](../CONTRIBUTING.md). Another place can be set with `RM3_TOOLCHAIN`.
- For comparing functions: `objdiff` (`~/rm3-toolchain/bin/objdiff-cli`, or the GUI).

## Build

```
python3 decomp/configure.py    # ~40 s: compile C/C++, splat config, splat, asm fixes, build.ninja
ninja -C decomp                # ~5 s: assemble, link, write the PSP ELF, check
```

The last line must be `OK: build/EBOOT.elf é idêntico ao original`. On a mismatch, the check says how
many bytes differ and in which section.

`configure.py` uses `~/rm3-venv/bin/python` when it exists. Use `--python` and `--binutils <prefix>`
to point elsewhere. `build.ninja` reruns the configuration by itself when the map or the names in
`symbols/` change.

## What is where

| Path | In git | What it is |
|---|---|---|
| `rm3.yaml` | yes, generated | the `splat` split, written by `tools/splat_config.py`. Don't edit it by hand: change the generator or the map |
| `eboot_layout.json` | yes | the shape of the ELF file: section table, entry point, flags, expected SHA-256. It is taken from the original by `tools/elf_pack.py extrair`, and holds no game bytes |
| `configure.py` | yes | runs the generator and `splat`, then writes `build.ninja` |
| `src/` | yes | decompiled C/C++. A file whose real name is unknown is `src/unknown/<start address>.cpp`. `src/lib/libtomcrypt/` holds LibTomCrypt 1.17 sources, unchanged (public domain) |
| `include/` | yes | shared headers. `unknown/` holds one partial view per type not identified yet (`UnkXXXXXXXX.h`) and the functions still in assembly (`functions.h`); `unknown.h` includes them all. `rm3_types.h` has the layout checks, `common/` the generic types. `libtomcrypt/` holds the library's own headers, unchanged; `libc/` holds minimal C headers |
| `symbol_addrs.txt` | no, generated | function starts and sizes, verified names, `switch` tables (from `symbols/` and `tools/unit_map.py`), plus the real names that C/C++ files use |
| `build/undefined_syms_src.txt` | no, generated | addresses read from the original binary: every name a C/C++ file uses without defining it, and the `splat` names of what the files define (local functions such as `_GLOBAL__I_`, data) |
| `rm3_expected.yaml`, `objdiff.json` | no, generated | the reference objects for `objdiff`, and its project file |
| `asm/`, `assets/`, `build/`, `include/*.inc`, `build.ninja` | no | `splat` output and build products: they are game data |

## How the build reproduces the binary

1. **Split.** `splat` cuts `.text` into one file per block of [`EBOOT_MAP.md`](../EBOOT_MAP.md):
   - game blocks are `asm/game/blkNN_<address>.s`, where NN is the block number in the map;
   - library code gets one file per matched object, `asm/lib/<library>/<object>.s`.

   The data sections are one file each (`.rodata`, `.data`, `.ctors`, `.dtors`, `.jcr`, `.bss`), cut
   around the data of each C/C++ file.
2. **Assemble.** binutils runs with `-march=allegrex -mabi=32`. `-mabi=32` is needed because `-mabi=eabi`
   rejects the register names `$t4`–`$t7`. The 487 VFPU instructions, which binutils does not know,
   become `.word` with the original text in a comment (`tools/asm_fixes.py`, which also turns off the
   assembler's automatic alignment of data, see below).
3. **Link.** `ld` uses `splat`'s linker script with `subalign: 4` and no extra alignment. Any padding
   would move `.lib.ent`, which starts at `0x08B2049C`.
4. **Write the PSP ELF.** `tools/elf_pack.py empacotar` writes the layout of the original file:
   - one `PT_LOAD` at offset `0x1000`, whose `p_paddr` is the file offset of `.rodata.sceModuleInfo`;
   - each section at `0x1000 + (address − 0x08804000)`;
   - `.shstrtab` with suffixes merged, as GNU ld does;
   - the section table at the end.
5. **Check.** `tools/elf_pack.py conferir` compares the SHA-256 with `eboot_layout.json` and, on a
   mismatch, lists the differing bytes per section.

## Not assembly yet

- **Tables kept as raw bytes.** About 89 KB, 1.5% of the image, is still included as bytes from
  `assets/` (`.incbin`):
  - the PSP module tables (`.lib.ent*`, `.lib.stub*`, `.rodata.sceModuleInfo`, `.rodata.sceResident`,
    `.rodata.sceNid`);
  - the exception tables of the C++ runtime (`.eh_frame`, `.gcc_except_table`).
- **Strings** in `.rodata` stay as `.word` for now, because the game mixes EUC-JP and Shift-JIS and
  string guessing is off.

None of this blocks phase 3. It only means those bytes cannot move yet.

## Decompiling a function (phase 3)

1. Write the function in `src/unknown/<address>.cpp`, or in the file named after the source path the
   binary leaks, if one does. Game code is C++. It is compiled with `-O2 -G0 -fno-exceptions -fno-rtti
   -ffunction-sections` (P-102, P-108); third-party C under `src/lib/` uses `-O3 -G0` (P-101).
2. **Types:** `#include "unknown.h"` gives every type known so far. A new type is a new header,
   `include/unknown/UnkXXXXXXXX.h` (named after its vtable, or the first function that shows it), listed
   in `include/unknown.h`, with an `RM3_OFFSET` line per known field. A function still in assembly
   that you call goes in `include/unknown/functions.h`. Never define a type inside the `.cpp`. Where
   named types go, and how to merge two views of one type: [CONVENTIONS.md](../CONVENTIONS.md), "Types".
   `py -3 -X utf8 tools/check_types.py` checks the rules (CI runs it).
3. **Names.**
   - A function you define keeps `splat`'s name (`func_XXXXXXXX`), with `extern "C"`, until it is named.
     A C++ member keeps its mangled name. Either way the assembly calls it by the name your object
     defines, and local functions and data get their addresses written by the generator. Nothing to
     declare.
   - Calls and data you *use* can have any name, real or `func_XXXXXXXX`. The address comes from the
     original binary at the same spot (`build/undefined_syms_src.txt`). Two different addresses for one
     name stop the build.
4. **Register it:** add one row per function to [`progress/decompiled.csv`](../progress/decompiled.csv)
   (`vaddr,bytes,arquivo`). The functions of one file must be neighbours in the binary, and a file must
   not cross an exact file end of the [map](../EBOOT_MAP.md). `tools/splat_config.py` cuts the file out
   of its assembly block. Out-of-line inline functions that the original kept inside the file (see
   below) get a row too, at their place among the others.
5. **Data.** Nothing to declare. `configure.py` compiles each file first. The generator then finds the
   file's `.rodata` and `.data` in the original, by the addresses its code uses and by the bytes
   (relocated words don't count). The `.bss` is placed by the addresses used. If the compiled data is
   not in the original, configure stops and says so. Data that no code of the file uses (or a file
   with no code at all) needs an **anchor**: a row whose address is outside `.text`, giving the start
   and size of that data section in the original (`0x099AD41C,3072,decomp/src/lib/…/crypt_cipher_descriptor.c`).
6. **Build:** `python3 decomp/configure.py && ninja -C decomp`. The check must still say `OK`.
7. **Compare:** if it is not identical, compare function by function with
   `objdiff-cli report generate -p decomp`, or the `objdiff` GUI on `decomp/`. The *target* is the
   original assembly of the same range; the *base* is your compiled file.

**With a local LLM** (T-64), `tools/llm_decomp.py` runs steps 1 and 7 in a loop:
1. a model on your own machine (Ollama, llama.cpp or LM Studio) writes the function;
2. `tools/psp_cc.sh` compiles it with the game's flags;
3. the result is compared with the original, and the side-by-side difference goes back to the model,
   until it matches.

Nothing enters the build that way. A matching candidate goes through `tools/llm_audit.py`, which
compiles it again and checks that every name it uses points to the address the original has there.
Then come review and steps 2 to 6, by hand. The process is in
[`docs/LOCAL_LLM.md`](../docs/LOCAL_LLM.md) (Portuguese). Only use it in a block you have claimed.

How the C/C++ side is built (P-105 in `docs/FINDINGS.md`):
- **Sony's toolchain.** Each file is compiled by psp-gcc 1.7.1 *and assembled by Sony's assembler
  (binutils 2.14)*. The modern assembler expands `move` and `break` differently, and changes 6 of the
  first 11 functions.
- **Linux temp folder.** Sony's 32-bit binaries can't open files on `/mnt/*`, and fail when standard
  output points there. So `tools/psp_cc.sh` compiles a copy in a temporary folder on the Linux disk.
- **Object fixes.** The old assembler writes a symbol table that modern `ld` rejects, which
  `tools/elf_fix_symtab.py` fixes. Its machine flag `0x00A20000` (Allegrex for Sony) means another CPU
  to modern binutils, so the link uses `--no-warn-mismatch`. The ELF header is written by `elf_pack`
  anyway.

How data is placed (P-106 in `docs/FINDINGS.md`, package T-61):
- **Alignment of data pieces.** A data piece of the assembly can start at an address that is not a
  multiple of 8, and two tools would then pad it:
  - `tools/splat_psp.py` runs `splat` with `spimdisasm`'s `SYMBOL_ALIGNMENT_REQUIRES_ALIGNED_SECTION`,
    so it adds no `.align` there;
  - `tools/asm_fixes.py` adds `.align 0`, so the assembler doesn't align `.double` either.
- **After a C/C++ file's data,** the assembly restarts at the next multiple of 4, which is where `ld`
  puts it.
- **Third-party sources.** They are compiled under the path their own build used, because `__FILE__`
  ends up in `.rodata`: LibTomCrypt sees `src/misc/zeromem.c` (`psp_cc.sh --nome`).

**`float` constants and static constructors** (P-107, package T-62):
- **`float` and `double` constants** (`.rodata.cst4`/`.cst8`) stay where the original has them, in the
  assembly `.rodata`. The original linker merged equal constants across files, so a file's
  constant may live in a much earlier file. After compiling, `tools/elf_cst_abs.py` reads the
  original `%hi`/`%lo` pair at each use. It checks that the instructions and the value are the same,
  then points the relocation at an external `D_<address>`. The file's own copy goes unused and is
  dropped. A wrong constant stops the build with both values.
- **Static constructors.** A file with a global object gets `_GLOBAL__I_` and a `.ctors` entry; with a
  global destructor, also `_GLOBAL__D_` and `.dtors`. The generator checks that each entry points to a
  function of the file and exists in the original table. The table itself stays in the assembly.

**COMDAT copies and data-only files** (P-108, package T-63):
- **`-ffunction-sections`.** The game's C++ was built with it: each function is its own `.text.<name>`
  section, and the linker script takes a C/C++ object's `(.text .text.*)` in the object's order. Without
  it, out-of-line inline functions could not sit between a file's static initializer and its
  `_GLOBAL__I_`, as they do in the original.
- **COMDAT copies.** A C++ file emits a copy of each inline function that was not inlined, each template
  instance and each vtable of a class without a key function (`.gnu.linkonce.*`). The original linker
  kept only the first copy. After compiling, `tools/elf_comdat.py` finds which code copies the original
  kept inside the file's range: the bytes must match, and every call or vtable slot must point where the
  original points. The choice must be unique.
  - A kept copy becomes `.text.<name>`, like the file's other functions.
  - A dropped copy, and every data copy (vtables), is renamed out of the link. Its symbols become
    undefined, and their addresses come from the original, like any outside symbol.
- **Data-only files** are placed by their anchor rows (step 5). If another file uses the data by name,
  the original address at that use must agree with the anchor.

**Not yet supported:** `COMMON` symbols (a global defined without an initializer in a C file, such as
LibTomCrypt's `ltc_mp`). Configure stops with a clear message when a file needs one.
