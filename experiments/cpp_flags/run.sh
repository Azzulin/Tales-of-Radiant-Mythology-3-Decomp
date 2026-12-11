#!/bin/bash
# Matrix: every candidate x compiler x optimisation level (+ optional extra flags), against the EBOOT.
# Runs in WSL from rm3-decomp/:  bash experiments/cpp_flags/run.sh [extra flags...]
# Prints one line per candidate: the (compiler, level) pairs that give IGUAL, or the best miss.
set -u
EXTRA="$*"
RAIZ=$(cd "$(dirname "$0")/../.." && pwd)
source "$RAIZ/experiments/compiler/compilers.sh"
OUT=$(mktemp -d)
cp -r "$RAIZ/experiments/cpp_flags" "$OUT/tree"   # 32-bit compilers fail on /mnt/d (see compilers.sh)
cd "$OUT/tree"
grep -v "^#" "${CAND:-candidates.txt}" | while read -r SRC SYM ADDR SIZE; do
  [ -z "$SRC" ] && continue
  hits=""; best=""
  for v in sony-1.7.1 sony-1.3.1; do
    for o in -O1 -O2 -O3 -Os; do
      obj="$OUT/$(basename "$SRC" .cpp)_$v$o.o"
      if ${CC[$v]} -c -G0 $o $EXTRA "$SRC" -o "$obj" 2>"$OUT/err"; then
        r=$($PY "$RAIZ/tools/compare_function.py" --obj "$obj" --func "$SYM" --addr "$ADDR" --tam "$SIZE" --elf "$RAIZ/base/EBOOT.elf" --quieto)
        case "$r" in IGUAL*) hits="$hits $v$o";; *) n=$(echo "$r" | awk '{print $3}'); best="$best $v$o:$n";; esac
      else
        best="$best $v$o:ERR($(grep -m1 -i error "$OUT/err" | cut -c1-60))"
      fi
    done
  done
  printf '%-12s %-24s IGUAL:%s | miss:%s\n' "$ADDR" "$SYM" "${hits:- -}" "${best:- -}"
done
echo "objects in $OUT"
