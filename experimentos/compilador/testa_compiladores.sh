#!/bin/bash
# Compila uma função com cada compilador candidato e cada otimização, e compara com o EBOOT.
# Roda no WSL. Uso (a partir de rm3-decomp/):
#   bash experimentos/compilador/testa_compiladores.sh <árvore> <fonte relativo> <função> <endereço> <bytes> [flags]
# Ex.: bash experimentos/compilador/testa_compiladores.sh experimentos/compilador/ltc src/misc/zeromem.c \
#        zeromem 0x08AB85C4 112
# A árvore é copiada para o disco Linux antes de compilar: os psp-gcc 1.x são de 32 bits e o stat()
# deles falha nos arquivos de /mnt/d ("Value too large for defined data type"). Compilar de dentro da
# árvore mantém o __FILE__ igual ao do jogo (ex.: "src/misc/zeromem.c").
set -u
ARVORE=$1; FONTE=$2; FUNC=$3; ADDR=$4; TAM=$5; shift 5; EXTRA="$*"
RAIZ=$(cd "$(dirname "$0")/../.." && pwd)
source "$(dirname "$0")/compiladores.sh"
OUT=$(mktemp -d)
cp -r "$ARVORE" "$OUT/arvore"
cd "$OUT/arvore"
for v in sony-1.3.1 sony-1.7.1 gcc-4.0.4a; do
  for o in -O0 -O1 -O2 -O3 -Os; do
    obj="$OUT/$v$o.o"
    if ${CC[$v]} -c -G0 $o $EXTRA -I include "$FONTE" -o "$obj" 2>"$OUT/err"; then
      r=$($PY "$RAIZ/ferramentas/compara_funcao.py" --obj "$obj" --func "$FUNC" --addr "$ADDR" --tam "$TAM" --elf "$RAIZ/base/EBOOT.elf" --quieto)
    else
      r="ERRO DE COMPILACAO: $(grep -v 'pspspecs\|Please install\|^$' "$OUT/err" | head -1)"
    fi
    printf '%-12s %-4s %s\n' "$v" "$o" "$r"
  done
done
echo "objetos em $OUT"
