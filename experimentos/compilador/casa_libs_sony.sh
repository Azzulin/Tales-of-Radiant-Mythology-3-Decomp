#!/bin/bash
# Casa as bibliotecas pré-compiladas de um pacote psp-gcc da Sony com o EBOOT (Fase 1.4).
# Uso (WSL, a partir de rm3-decomp/): bash experimentos/compilador/casa_libs_sony.sh <1.3.1|1.7.1>
# Cada biblioteca é comparada com a faixa onde ela deve estar; resultado em resultados/libs_<v>_<lib>.csv
cd "$(dirname "$0")/../.."
V=$1; P=~/rm3-toolchain/psp-gcc-$V; PY=~/rm3-venv/bin/python
OUT=$(mktemp -d)
casa() {  # lib.a  de  até
  local a=$1 nome; nome=$(basename "$a" .a)
  mkdir -p "$OUT/$nome" && (cd "$OUT/$nome" && ar x "$a")
  printf '%-12s ' "$nome"
  $PY ferramentas/casa_objeto.py "$OUT/$nome"/*.o --de "$2" --ate "$3" \
      --csv "experimentos/compilador/resultados/libs_${V}_${nome}.csv" | tail -1
}
casa "$P/psp/lib/libsupc++.a"  0x08ACC368 0x08AF85F0
casa "$P/psp/lib/libstdc++.a"  0x08ACC368 0x08AF85F0
casa "$P/psp/lib/libc.a"       0x08AF85F0 0x08B1F844
casa "$P/psp/lib/libm.a"       0x08804040 0x08B1F844
casa "$(ls $P/lib/gcc-lib/psp/*/libgcc.a)" 0x08804040 0x08B1F844
