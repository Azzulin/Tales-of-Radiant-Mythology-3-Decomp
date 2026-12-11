#!/bin/bash
# Compila TODOS os .c de uma árvore de terceiros com um compilador/otimização e casa cada função com
# o EBOOT numa faixa de endereços (Fase 1.4). Roda no WSL, a partir de rm3-decomp/:
#   bash experimentos/compilador/casa_biblioteca.sh <árvore> <versão> <otimização> <de> <até> <saida.csv> [flags]
# Ex.: bash experimentos/compilador/casa_biblioteca.sh experimentos/compilador/terceiros/libtomcrypt-1.17 \
#        sony-1.7.1 -O3 0x08AB0000 0x08ACC368 experimentos/compilador/resultados/ltc_sony-1.7.1_O3.csv
# Arquivos que não compilam (ex.: descritores de bibliotecas de matemática ausentes) são listados e pulados.
set -u
ARVORE=$1; V=$2; OPT=$3; DE=$4; ATE=$5; SAIDA=$6; shift 6; EXTRA="$*"
RAIZ=$(cd "$(dirname "$0")/../.." && pwd)
LIBC=$(cd "$(dirname "$0")/libc_minima" && pwd)
source "$(dirname "$0")/compiladores.sh"
OUT=$(mktemp -d)
cp -r "$ARVORE" "$OUT/arvore"; cp -r "$LIBC" "$OUT/libc"
cd "$OUT/arvore"
ok=0; falhas=()
while IFS= read -r f; do
  o="$OUT/obj/${f//\//_}.o"; mkdir -p "$OUT/obj"
  if ${CC[$V]} -c -G0 $OPT $EXTRA -I src/headers -I "$OUT/libc" "$f" -o "$o" 2>/dev/null; then ok=$((ok+1)); else falhas+=("$f"); fi
done < <(find src -name '*.c' | sort)
echo "$V $OPT $EXTRA: $ok arquivos compilados, ${#falhas[@]} falharam: ${falhas[*]:0:6}"
cd "$RAIZ"
mkdir -p "$(dirname "$SAIDA")"
$PY ferramentas/casa_objeto.py "$OUT"/obj/*.o --de "$DE" --ate "$ATE" --csv "$SAIDA" | tail -1
