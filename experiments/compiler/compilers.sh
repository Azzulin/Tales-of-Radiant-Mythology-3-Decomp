#!/bin/bash
# Configuração comum dos compiladores candidatos (Fase 1.4). Fonte com: source compilers.sh
# Define o array associativo CC[versão] = linha de comando do compilador.
T=${RM3_TOOLCHAIN:-$HOME/rm3-toolchain}   # outro lugar: export RM3_TOOLCHAIN=... (tools/setup_wsl.sh)
# montador único: o binutils 2.14 da Sony que vem no psp-gcc 1.3.1 (o "as" do pacote 1.7.1 está vazio)
mkdir -p "$T/as-sony"
ln -sf "$T/psp-gcc-1.3.1/bin/psp-as" "$T/as-sony/as"
# o 4.0.4a não traz montador: o README dele manda usar o da Sony, filtrando -mno-pdr
L404=$T/psp-gcc-4.0.4a/psp-gcc-4.0.4a/libexec/gcc/psp/4.0.4
if [ ! -e "$L404/as" ]; then
  ln -sf "$T/psp-gcc-1.3.1/bin/psp-as" "$L404/sony-as"
  printf '#!/bin/sh\nfor a; do shift; [ "$a" = -mno-pdr ] || set -- "$@" "$a"; done\nexec "$(dirname "$0")/sony-as" "$@"\n' > "$L404/as"
  chmod +x "$L404/as"
fi
declare -gA CC=(
  [sony-1.3.1]="$T/psp-gcc-1.3.1/bin/psp-gcc"
  [sony-1.7.1]="$T/psp-gcc-1.7.1/psp/bin/gcc -B $T/psp-gcc-1.7.1/lib/gcc-lib/psp/3.3.3+allegrex-2.2.2-psp-1.7.1/ -B $T/as-sony/"
  [gcc-4.0.4a]="$T/psp-gcc-4.0.4a/psp-gcc-4.0.4a/bin/psp-gcc"
)
PY=${RM3_VENV:-$HOME/rm3-venv}/bin/python
