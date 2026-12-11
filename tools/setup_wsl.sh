#!/bin/bash
# Prepara o ambiente Linux/WSL da decomp numa máquina nova (ou confere o que já existe).
#
# Uso (a partir de rm3-decomp/, no WSL ou Linux x86-64):
#     bash tools/setup_wsl.sh
#
# O que faz, nesta ordem (rodar de novo não refaz o que já está certo):
#   1. confere os pacotes do sistema; se faltar algum, mostra o `sudo apt install` e para (é o único passo
#      que precisa de senha);
#   2. cria o venv Python com as versões fixas de decomp/requirements.txt;
#   3. baixa os compiladores da Sony (psp-gcc 1.7.1 e 1.3.1, do decomp.me), o psp-gcc 4.0.4a (só
#      comparação) e o objdiff-cli 3.8.3, e confere o SHA-256 de cada um;
#   4. extrai tudo no lugar que os scripts esperam e prepara os links do montador da Sony;
#   5. testa: compila uma função com o psp-gcc 1.7.1 (prova que os binários de 32 bits rodam) e, se
#      base/EBOOT.elf já existe, monta o EBOOT inteiro e confere o SHA-256 (marco M0).
#
# Lugares (mude com variáveis de ambiente): RM3_TOOLCHAIN (padrão ~/rm3-toolchain), RM3_VENV (padrão
# ~/rm3-venv). Os scripts do projeto leem as mesmas variáveis.
set -euo pipefail
RAIZ=$(cd "$(dirname "$0")/.." && pwd)
TC=${RM3_TOOLCHAIN:-$HOME/rm3-toolchain}
VENV=${RM3_VENV:-$HOME/rm3-venv}
export RM3_TOOLCHAIN=$TC RM3_VENV=$VENV

echo "== 1. pacotes do sistema"
PACOTES="build-essential ninja-build binutils-mipsel-linux-gnu libc6-i386 lib32stdc++6 python3-venv curl git"
faltam=""
for p in $PACOTES; do dpkg -s "$p" >/dev/null 2>&1 || faltam="$faltam $p"; done
if [ -n "$faltam" ]; then
  echo "faltam pacotes:$faltam"
  echo "rode (pede senha):  sudo apt update && sudo apt install -y$faltam"
  echo "e depois rode este script de novo."
  exit 1
fi
v=$(mipsel-linux-gnu-as --version | head -1 | grep -oE '[0-9]+\.[0-9]+' | head -1)
if [ "$(printf '%s\n2.41\n' "$v" | sort -V | head -1)" != "2.41" ]; then
  echo "binutils-mipsel-linux-gnu $v é velho demais: o build precisa de 2.41 ou mais novo (-march=allegrex)"
  exit 1
fi
echo "ok (binutils mipsel $v)"

echo "== 2. venv Python em $VENV"
[ -x "$VENV/bin/python" ] || python3 -m venv "$VENV"
"$VENV/bin/pip" install -q --upgrade pip
"$VENV/bin/pip" install -q -r "$RAIZ/decomp/requirements.txt"
"$VENV/bin/python" -c "import splat, spimdisasm, rabbitizer; print('ok (splat, spimdisasm', spimdisasm.__version__ + ')')"

echo "== 3. downloads em $TC/_downloads"
mkdir -p "$TC/_downloads" "$TC/bin"
baixar() {  # nome url sha256
  local f="$TC/_downloads/$1"
  if [ -f "$f" ] && echo "$3  $f" | sha256sum -c --status; then echo "ok   $1"; return; fi
  curl -fsSL --retry 3 -o "$f.part" "$2"
  if ! echo "$3  $f.part" | sha256sum -c --status; then
    echo "SHA-256 errado em $1 (esperado $3): o arquivo do servidor mudou; não continue sem conferir"
    rm -f "$f.part"; exit 1
  fi
  mv "$f.part" "$f"; echo "novo $1"
}
baixar psp-gcc-1.7.1.tar.gz https://github.com/decompme/compilers/releases/download/compilers/psp-gcc-1.7.1.tar.gz \
  55d4267b1d74855157501d5fd61ed31b68d961a737306b5831b582a2d58f3484
baixar psp-gcc-1.3.1.tar.gz https://github.com/decompme/compilers/releases/download/compilers/psp-gcc-1.3.1.tar.gz \
  788b6d2c0ed920da6b1e5a350d23dd7ea05820526e23f9b5b967b3b238ea2e2e
baixar psp-gcc-4.0.4a.tar.xz https://github.com/tge-was-taken/psp-gcc-4.0.4a/releases/download/v4.0.4b/psp-gcc-4.0.4a.tar.xz \
  6603e3240ec2bdc1c613543b63a70c8cd17bb7c4bcce81850b13a3f5cda56520
baixar objdiff-cli-linux-x86_64 https://github.com/encounter/objdiff/releases/download/v3.8.3/objdiff-cli-linux-x86_64 \
  e823ae932a56c68dcd86b68d12f2268c953e0c027402162c8a6dfa6a00d65008

echo "== 4. extração"
if [ ! -x "$TC/psp-gcc-1.7.1/psp/bin/gcc" ]; then
  mkdir -p "$TC/psp-gcc-1.7.1" && tar xzf "$TC/_downloads/psp-gcc-1.7.1.tar.gz" -C "$TC/psp-gcc-1.7.1"
fi
if [ ! -x "$TC/psp-gcc-1.3.1/bin/psp-as" ]; then
  mkdir -p "$TC/psp-gcc-1.3.1" && tar xzf "$TC/_downloads/psp-gcc-1.3.1.tar.gz" -C "$TC/psp-gcc-1.3.1"
fi
if [ ! -d "$TC/psp-gcc-4.0.4a/psp-gcc-4.0.4a" ]; then
  mkdir -p "$TC/psp-gcc-4.0.4a" && tar xJf "$TC/_downloads/psp-gcc-4.0.4a.tar.xz" -C "$TC/psp-gcc-4.0.4a"
fi
install -m 755 "$TC/_downloads/objdiff-cli-linux-x86_64" "$TC/bin/objdiff-cli"
# links do montador da Sony (o "as" do pacote 1.7.1 está vazio: usa-se o do 1.3.1)
bash -c "source '$RAIZ/experiments/compiler/compilers.sh'"
echo "ok"

echo "== 5. testes"
T=$(mktemp -d)
printf 'int f(int a, int b) { return a < b ? a : b; }\n' > "$T/t.c"
(cd "$T" && "$TC/psp-gcc-1.7.1/psp/bin/gcc" -B "$TC/psp-gcc-1.7.1/lib/gcc-lib/psp/3.3.3+allegrex-2.2.2-psp-1.7.1/" \
  -B "$TC/as-sony/" -c -O2 -G0 t.c -o t.o >/dev/null 2>&1) \
  || { echo "o psp-gcc 1.7.1 não roda: confira libc6-i386 e lib32stdc++6"; exit 1; }
rm -rf "$T"
echo "ok   psp-gcc 1.7.1 compila"
"$TC/bin/objdiff-cli" --version
if [ -f "$RAIZ/base/EBOOT.elf" ]; then
  echo "base/EBOOT.elf existe: montando o EBOOT a partir do asm (~1 min)"
  cd "$RAIZ"
  "$VENV/bin/python" decomp/configure.py >/tmp/rm3_setup_configure.log 2>&1 \
    || { echo "configure falhou; veja /tmp/rm3_setup_configure.log"; exit 1; }
  ninja -C decomp | tail -1
else
  echo "falta base/EBOOT.elf: prepare com tools/prepare_base.py (CLAUDE.md, 'Primeira vez numa máquina nova')"
  echo "e depois: python3 decomp/configure.py && ninja -C decomp"
fi
echo "AMBIENTE PRONTO"
