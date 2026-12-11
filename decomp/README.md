# decomp/: building the EBOOT from assembly

**Milestone M0 reached (11/12/2026).** The build turns the disassembly into an ELF that is
byte-identical to `base/EBOOT.elf` (SHA-256 `d87163b5…`).

From here on, every change (a function rewritten in C, a new name, a finer split) must keep this
check passing. The problems met on the way and the facts about the ELF format are recorded as P-104
in [`docs/FINDINGS.md`](../docs/FINDINGS.md).

Packages: [T-50](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/issues/33) (`splat`
configuration), [T-51](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/issues/34)
(build), [T-52](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/issues/35) (check).

## Requirements (Linux or WSL)

- `base/` prepared by `tools/prepare_base.py` (see the main [README](../README.md)).
- Python 3 with `splat64` (tested: splat64 0.50.1, spimdisasm 1.43.0, rabbitizer 1.16.2). The
  `pip install` line is in [CONTRIBUTING.md](../CONTRIBUTING.md).
- MIPS binutils that know the Allegrex: `mipsel-linux-gnu-as`, `-ld` and `-objcopy` **2.41 or newer**.
  On Ubuntu this is the package `binutils-mipsel-linux-gnu`; 2.45 is tested.
- `ninja`.

## Build

```
python3 decomp/configure.py    # ~30 s: splat config, splat, VFPU fix, build.ninja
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
| `symbol_addrs.txt` | no, generated | function starts and sizes, verified names, `switch` tables (from `symbols/` and `tools/unit_map.py`) |
| `asm/`, `assets/`, `build/`, `include/*.inc`, `build.ninja` | no | `splat` output and build products: they are game data |

## How the build reproduces the binary

1. **Split.** `splat` cuts `.text` into one file per block of [`EBOOT_MAP.md`](../EBOOT_MAP.md):
   - game blocks are `asm/game/blkNN_<address>.s`, where NN is the block number in the map;
   - library code gets one file per matched object, `asm/lib/<library>/<object>.s`.

   The data sections stay whole: `.rodata`, `.data`, `.ctors`, `.dtors`, `.jcr` and `.bss`.
2. **Assemble.** binutils runs with `-march=allegrex -mabi=32`. `-mabi=32` is needed because `-mabi=eabi`
   rejects the register names `$t4`–`$t7`. The 487 VFPU instructions, which binutils does not know,
   become `.word` with the original text in a comment (`tools/vfpu_words.py`).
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
