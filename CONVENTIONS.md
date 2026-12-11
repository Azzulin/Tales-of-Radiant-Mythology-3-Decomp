# Conventions

One way of naming and writing things, so that work from different people fits together without
renaming passes. When a rule here and a habit of yours disagree, follow the rule; if the rule is
wrong, propose a change to this file in a pull request.

## Function names (`symbols/manual_names.csv`)

The file holds one `vaddr,name` line per function, sorted by address. Names must match
`[A-Za-z_][A-Za-z0-9_:~<>,]*`; `tools/manual_names.py --verificar` checks this, and also
rejects one name used at two addresses.

**Which name wins.** A verified name (Sony import, libc SHA-1, byte-identical library match) always
wins over a manual one. Between two manual names, the one already in `main` stays, and the conflict is
discussed in the pull request. Don't rename someone else's function in passing: if you think a name is
wrong, say so in a pull request that only does that, with the evidence.

**Library code.** Keep exactly the name the library uses, including C++ mangling as it appears in the
prebuilt library (`_ZNSs6resizeEj`, `__sfvwrite`, `twofish_keysize`). Don't demangle and don't
"improve" it.

**Game code, by what is known:**

| What you know | Name it | Example |
|---|---|---|
| The class and the method (a string, a source path, a constructor, a vtable) | `Class::method`, keeping the original style of the class name when the binary shows it | `cStMBModel::Draw`, `FontCache::GetGlyph` |
| What it does and which area, but not the class | `Area_VerbObject`, with `Area` taken from the list below | `Text_DrawString`, `File_OpenBdiEntry` |
| Only roughly what it does | **leave it unnamed** (`FUN_…`). A guessed name costs more than no name, because others build on it | — |

When the class becomes known later, rename `Area_VerbObject` to `Class::method` in a pull request that
gives the evidence.

**Areas** (the same as the `area:` labels and the T-20 to T-31 packages in [`WORK_PACKAGES.md`](WORK_PACKAGES.md)):

| Area prefix | Covers |
|---|---|
| `Text` | font, glyphs, text drawing, dialogue box, text-format readers |
| `File` | file system, UMD, `namco.bdi`, archive formats |
| `Sound` | `sceSas`, Atrac3+, audio channels |
| `Movie` | `sceMpeg`, cutscene playback |
| `Save` | save data, system dialogs (`sceUtility`) |
| `Gfx` | GE lists, display, textures, models |
| `Sys` | threads, memory, module loading, timers |
| `Input` | controller, power, clock |
| `Crypto` | the game's own cryptography (not the LibTomCrypt library itself) |
| `Main` | startup, main loop, scene switching |
| `MonsterBook` | the monster book |
| `Battle` | the EBOOT side of battle, the `EXP_ALFASYSTEM` API |

A new area is added here first, in its own pull request.

**Spelling.** English. `PascalCase` for areas, classes and the verb-object part (`Text_DrawString`,
not `text_draw_string`). Common abbreviations only (`Init`, `Ctx`, `Buf`, `Idx`, `Num`). No
addresses inside names (the address is already the key) and no `unk`, `maybe`, `test`, `tmp`.

## Types, globals, source files (phase 3)

These rules apply once the byte-identical build exists (milestone M0). They are written now so that the
first decompiled files already follow them.

- **Types:** `PascalCase`, original class names when known. One definition per type, in a shared
  header under `include/`; never define a type in a `.cpp`. Where each type goes and how two views of
  one type merge: "Types" below.
- **Globals:** `g_` + `camelCase` (`g_fontCache`); file-local statics: `s_` + `camelCase`.
- **Source files:** mirror the paths the binary leaks (`src/sys/gui/FontCache.cpp`,
  `src/tow/crypt/nsv_cipher_rsa.cpp`). A file whose real name is unknown is named after its start
  address (`src/unknown/08A04184.cpp`) until the name is found.
- **Only matching code enters the build.** A function is in the build when its row is in
  `progress/decompiled.csv`; `tools/splat_config.py` then cuts its file out of the assembly. The
  functions of one file must be neighbours, so a file ends just before a function that doesn't match
  yet. Work in progress can stay in the same `.cpp` inside `#ifdef NON_MATCHING`, which the build never
  defines. Such a pull request carries the `non-matching` label. Details: `decomp/README.md`.
- **Linkage:** functions you define keep `splat`'s name (`func_XXXXXXXX`) with `extern "C"` until they
  are named; a C++ member keeps its mangled name. Nothing needs declaring: the generator gives the
  assembly the name your object defines, and reads every other address from the original binary.
- **Third-party code** (`src/lib/`) is the library's own source, unchanged, with its own headers in
  `include/<library>/`. A library file enters the build only when every function in it matches.

## Types (package T-60)

A type starts as a **partial view**: only the fields that decompiled code touches, at their offsets,
with padding (`char padXXX[...]`) in between. Every header is under `decomp/include/`, and
`tools/check_types.py` (run by CI) checks the rules marked ✔.

**Where a type goes:**

| What is known | Header | Example |
|---|---|---|
| Nothing but its shape | `include/unknown/UnkXXXXXXXX.h`, one per type, file name = type name ✔ | `unknown/Unk08D33868.h` |
| Its real name, and the binary leaks its source path | the same path under `include/`, with `.h` | `include/sys/gui/FontCache.h` |
| Its real name, but no path | `include/<area>/<Class>.h`, with the area of the list above, in lower case | `include/text/GlyphCache.h` |
| A small generic type many areas pass around (a vector) | `include/common/` | `common/vec.h` (`Vec3f`, `Vec4i`) |

- **The name of an unknown view.** If the type has a vtable, the name is the address where its slots
  start (`Unk08D33868`): the vtable is the type's identity. The `_ZTV` symbol is 8 bytes earlier. Without
  a vtable, the name is the first function that shows the type (`Unk0883B1F8`). A helper type that only
  one view shows takes that view's name plus a word (`Unk0880B5FCHandler`). Say in the comment which
  functions and addresses show the type, and the vtable as "vtable slots start at 0x…" ✔.
- **`include/unknown.h`** includes every view, sorted ✔, so a `.cpp` needs one `#include`.
- **Functions still in assembly** that C/C++ calls, and globals of files not decompiled yet, are declared
  in `include/unknown/functions.h`, with `extern "C"` and splat's name, sorted by address. A member
  function goes in its class's header instead.
- **Fields.** Name a field after what the code shows it is (`m_owner`, `m_value`). Until then, use its
  offset (`m_45C`). Members always start with `m_`; plain vectors keep `x`, `y`, `z`.
- **Offsets are checked.** After each type, write one `RM3_OFFSET(Type, field, 0x…)` per field whose
  offset is known (`include/rm3_types.h`), and `RM3_SIZE(Type, 0x…)` when the size is known. A wrong
  layout then stops the compile instead of silently changing code elsewhere. The check emits no bytes.

**Two views of one type.** They are the same type when they share a vtable ✔ or a constructor, or when
code passes a pointer of one where the other is expected at the same offsets. Merge them in one pull
request:
1. **The surviving name.** The real name wins if it is known. Otherwise the view named after the vtable
   wins. Otherwise the one with the lower address wins.
2. **Fields merge by offset.** If both views name the same offset, they must agree on size and type. If
   they don't, one view is wrong: find out which before merging. Keep every `RM3_OFFSET` line of both.
3. **Remove the other header,** and rename its uses in `src/` and in `include/unknown.h`.
4. **The build must stay identical.** A C++ member's mangled name changes with its class name, but the
   generator takes names from the objects, so there is nothing to edit by hand. Record the evidence in
   the comment of the surviving type.

When a view gets its real name, move it to its real header (table above) the same way.

## Findings (`docs/FINDINGS.md`)

A new entry in a pull request is titled **`P-NOVO`**, never with a number: the number is given after
merging, so two open pull requests never fight over the same one. Format:

```
## P-NOVO — One-line statement of what is now known  ✅ 11/12/2026

What was found (addresses, sizes, behaviour).

**How it was verified.** Tool, command, observation.

**How to reproduce.** The command, from a fresh clone with `base/` built.
```

Status marks: ✅ verified · ⚠️ not verified · 🔬 being tested. Correcting an old entry is a new entry
(or a "Correção ao P-NN" note), never an edit that erases what was there. Entries may be in English or
Portuguese.

## File and folder names

- **English**, always (decision D11). Internal documents may be written in Portuguese, but their file
  names are English.
- Scripts and data: `snake_case` (`tools/manual_names.py`, `symbols/ghidra_functions.csv`). Top-level
  documents: `UPPER_CASE.md` (`WORK_PACKAGES.md`). Ghidra scripts: `Rm3` + `PascalCase` verb
  (`Rm3ExportNames.java`), and the Java class has the same name as the file.
- New tools go in `tools/`, Ghidra scripts in `ghidra/scripts/`, compiler experiments in
  `experiments/compiler/`.
- Command-line options (`--aplicar`, `--verificar`...), CSV columns and tool output are still in
  Portuguese. Keep them as they are: renaming them is a package of its own, not a side change.

## Branches, commits and pull requests

- **Branch:** `t20-text-names`, `t08-ltc-rest`: the package ID first.
- **One package per pull request.** Naming pull requests up to about 200 names, so they can be
  reviewed; split bigger ones by sub-area.
- **Pull request title:** `T-20: name 40 text-drawing functions`. Pull requests are squash-merged, so the
  title becomes the commit in `main`; write it as the summary of the change.
- **Commits inside the branch:** short and in the imperative, English or Portuguese. They disappear
  into the squash, so no need to polish them.
- **Generated files:** see [CONTRIBUTING.md](CONTRIBUTING.md) ("Pull requests") for which files you
  regenerate and which you leave alone.
