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

A file with no functions, such as `misc/crypt/crypt_cipher_descriptor.c` (the cipher table, 3,072 bytes
of `.bss`), gets one row per data section instead: its address and size in the original
(`0x099AD41C,3072,…`). Files whose table is a `COMMON` symbol (`crypt_ltc_mp_descriptor.c`) can't enter
yet (`decomp/README.md`).
