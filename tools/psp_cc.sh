#!/bin/bash
# Compila um .c/.cpp do build com o psp-gcc 1.7.1 da Sony e o montador dele (Fase 3).
#
# Uso (a partir de decomp/, como o ninja chama):
#     bash ../tools/psp_cc.sh [--nome <caminho lógico>] [--inicio <endereço> --fim <endereço>] <saída.o> <fonte> [flags...]
#
# --inicio/--fim: onde o código do arquivo fica no EBOOT. Com eles, as cópias COMDAT (`.gnu.linkonce.*`)
# que o original não manteve no arquivo são descartadas (tools/elf_comdat.py, T-63), e as constantes
# float/double do objeto passam a ser as do original, no lugar onde o original as tem
# (tools/elf_cst_abs.py, T-62).
#
# --nome: o caminho com que o compilador vê o arquivo, que vira o __FILE__ dos asserts. A LibTomCrypt
# original foi compilada da raiz da árvore dela (`src/misc/zeromem.c`), e essa string está no .rodata.
#
# Por que um invólucro:
#   - o código compilado tem de passar pelo montador da Sony (binutils 2.14), não pelo 2.45 do build do
#     asm: os dois expandem `move` e `break` de jeitos diferentes, e 6 das 11 funções do T-01 mudam
#     (P-105);
#   - o objeto passa por tools/elf_fix_symtab.py: o ld moderno recusa o `sh_info` do `.symtab` que o
#     montador 2.14 escreve;
#   - os binários da Sony são de 32 bits e falham com EOVERFLOW ("Value too large for defined data type")
#     ao abrir arquivos em /mnt/* e também lendo da entrada padrão. Então o fonte e o include/ são
#     copiados para uma pasta temporária no disco do Linux, o compilador roda lá, e o objeto volta.
set -euo pipefail
nome=""
inicio=""
fim=""
while [ "${1:-}" = "--nome" ] || [ "${1:-}" = "--inicio" ] || [ "${1:-}" = "--fim" ]; do
  case "$1" in
    --nome) nome=$2 ;;
    --inicio) inicio=$2 ;;
    --fim) fim=$2 ;;
  esac
  shift 2
done
saida=$1
fonte=$2
shift 2
nome=${nome:-$fonte}
AQUI=$(cd "$(dirname "$0")" && pwd)
# o mesmo psp-gcc 1.7.1 de experiments/compiler/compilers.sh, sem a preparação dos links (que o
# configure.py faz uma vez): várias compilações em paralelo não podem recriar os mesmos links
TC=${RM3_TOOLCHAIN:-$HOME/rm3-toolchain}
CC="$TC/psp-gcc-1.7.1/psp/bin/gcc -B $TC/psp-gcc-1.7.1/lib/gcc-lib/psp/3.3.3+allegrex-2.2.2-psp-1.7.1/ -B $TC/as-sony/"
if [ ! -e "$TC/as-sony/as" ]; then
  echo "falta $TC/as-sony/as: rode python3 decomp/configure.py" >&2
  exit 1
fi
T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT
mkdir -p "$T/$(dirname "$nome")"
cp "$fonte" "$T/$nome"
if [ -d include ]; then cp -r include "$T/include"; fi
if ! (cd "$T" && $CC -c "$@" -I include "$nome" -o out.o >/dev/null 2>err.txt); then
  grep -v "pspspecs\|Please install" "$T/err.txt" >&2 || true
  exit 1
fi
grep -v "pspspecs\|Please install" "$T/err.txt" >&2 || true
# o ld moderno recusa a tabela de símbolos do montador 2.14 como ela sai (tools/elf_fix_symtab.py)
python3 "$AQUI/elf_fix_symtab.py" "$T/out.o"
if [ -n "$inicio" ] && [ -n "$fim" ]; then
  python3 "$AQUI/elf_comdat.py" "$T/out.o" --inicio "$inicio" --fim "$fim" --elf "$AQUI/../base/EBOOT.elf"
fi
if [ -n "$inicio" ]; then
  python3 "$AQUI/elf_cst_abs.py" "$T/out.o" --inicio "$inicio" --elf "$AQUI/../base/EBOOT.elf"
fi
mkdir -p "$(dirname "$saida")"
cp "$T/out.o" "$saida"
