#!/bin/bash
# Testa variantes de configuração da LibTomCrypt em arquivos escolhidos (Fase 1.4).
# Uso: bash experimentos/compilador/variantes_ltc.sh <versão> <arquivo.c relativo> [...]
cd "$(dirname "$0")/../.."
RAIZ=$PWD; V=$1; shift
source experimentos/compilador/compiladores.sh
OUT=$(mktemp -d); cp -r experimentos/compilador/terceiros/libtomcrypt-1.17 "$OUT/a"; cp -r experimentos/compilador/libc_minima "$OUT/libc"
for var in "" "-DENDIAN_LITTLE -DENDIAN_32BITWORD" "-DENDIAN_LITTLE -DENDIAN_32BITWORD -DLTC_FAST" \
           "-DLTC_TWOFISH_SMALL" "-DLTC_TWOFISH_TABLES" "-DLTC_SMALL_CODE" "-DLTC_NO_ROLC" "-DLTC_NO_BSWAP"; do
  objs=()
  for f in "$@"; do
    o="$OUT/$(basename "$f").o"
    (cd "$OUT/a" && ${CC[$V]} -c -G0 -O3 $var -I src/headers -I "$OUT/libc" "$f" -o "$o" 2>/dev/null) && objs+=("$o")
  done
  echo "== ${var:-(padrão)}"
  $PY ferramentas/casa_objeto.py "${objs[@]}" --de 0x08AB0000 --ate 0x08ACC368 | grep -E "twofish_(ecb|setup|keysize|done)|sha1_(process|compress|done|init)|^total"
done
