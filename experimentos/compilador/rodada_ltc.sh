#!/bin/bash
# Rodada completa da LibTomCrypt 1.17: cada compilador x otimização. Resultados em resultados/.
cd "$(dirname "$0")/../.."
for cfg in "sony-1.7.1 -O3" "sony-1.3.1 -O3" "sony-1.7.1 -O2" "gcc-4.0.4a -O3" "gcc-4.0.4a -O2"; do
  set -- $cfg
  bash experimentos/compilador/casa_biblioteca.sh experimentos/compilador/terceiros/libtomcrypt-1.17 \
    "$1" "$2" 0x08AB0000 0x08ACC368 "experimentos/compilador/resultados/ltc_$1_${2#-}.csv"
done
