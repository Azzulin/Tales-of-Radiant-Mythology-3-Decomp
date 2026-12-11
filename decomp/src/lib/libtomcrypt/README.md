# LibTomCrypt 1.17 (third-party source, unchanged)

These files are copied as they are from LibTomCrypt 1.17 (Tom St Denis), which the game links
(P-101). Its license: "LibTomCrypt is public domain." The headers are in `decomp/include/libtomcrypt/`,
also unchanged.

Each object here is byte-identical to the game's copy when compiled with psp-gcc 1.7.1 `-O3 -G0`, under
the path the library's own build used (`src/...`, which `__FILE__` puts into `.rodata`). See
`decomp/configure.py` (`CFLAGS`) and `tools/psp_cc.sh --nome`.

To add another object: copy the `.c` file with its path under `src/` here; add a row per function to
`progress/decompiled.csv`; then run `python3 decomp/configure.py && ninja -C decomp`. Only objects whose
every function matches can enter the build (package T-08).
