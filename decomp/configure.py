#!/usr/bin/env python3
"""Configura o build do EBOOT a partir do asm (T-51): roda o splat e escreve o build.ninja.

Roda no Linux/WSL, a partir de qualquer pasta:

    python3 decomp/configure.py        # splat_config + splat + vfpu_words + build.ninja
    ninja -C decomp                    # monta, linka, empacota e confere o SHA-256 (marco M0)

Precisa de: o venv do projeto com splat64 (ou `--python`), binutils com `-march=allegrex`
(`mipsel-linux-gnu-as`/`-ld`/`-objcopy` 2.41 ou mais novo; outro prefixo com `--binutils`), ninja,
e o `base/EBOOT.elf` montado por `tools/prepare_base.py`. O `build.ninja` refaz a configuração sozinho
quando o mapa (`symbols/units.csv`), os nomes (`symbols/eboot.csv`, `symbols/ghidra_functions.csv`), o
gerador ou este arquivo mudam.

`rm3.yaml` (versionado) e `symbol_addrs.txt` (fora do git: sai inteiro de `symbols/`) são escritos por
`tools/splat_config.py`, que este script roda antes do splat.

O que sai (tudo fora do git: é dado do jogo):
  asm/, assets/          o que o splat extrai (assets/ = as tabelas do PSP e de exceção, em binário)
  build/eboot.ld         linker script do splat
  build/eboot_linked.elf o que o ld linka
  build/EBOOT.elf        o ELF no formato do PSP (tools/elf_pack.py)
"""
import argparse
import os
import re
import shlex
import subprocess
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
ASFLAGS = '-march=allegrex -mabi=32 -EL -G0 -no-pad-sections -I include'


def rodar(cmd):
    print('+', ' '.join(shlex.quote(c) for c in cmd), flush=True)
    subprocess.run(cmd, cwd=AQUI, check=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--python', default=os.path.expanduser('~/rm3-venv/bin/python')
                    if os.path.exists(os.path.expanduser('~/rm3-venv/bin/python')) else sys.executable,
                    help='python com o splat64 instalado')
    ap.add_argument('--binutils', default='mipsel-linux-gnu-', help='prefixo do as/ld/objcopy')
    ap.add_argument('--sem-split', action='store_true', help='não roda o splat (usa o asm que já existe)')
    a = ap.parse_args()

    if not os.path.exists(os.path.join(RAIZ, 'base', 'EBOOT.elf')):
        sys.exit('falta base/EBOOT.elf: rode tools/prepare_base.py (veja 00_READ_FIRST.md)')
    if not a.sem_split:
        rodar([a.python, os.path.join(RAIZ, 'tools', 'splat_config.py'), '--aplicar'])
        rodar([a.python, '-m', 'splat', 'split', 'rm3.yaml'])
        rodar([a.python, os.path.join(RAIZ, 'tools', 'vfpu_words.py'), 'asm'])

    ld = open(os.path.join(AQUI, 'build', 'eboot.ld'), encoding='utf-8').read()
    objetos = list(dict.fromkeys(re.findall(r'(build/\S+?\.o)\(', ld)))
    py = shlex.quote(a.python)
    b = a.binutils
    L = ['# Gerado por configure.py. Não editar à mão.', '',
         f'python = {py}', f'as = {b}as', f'ld = {b}ld', f'objcopy = {b}objcopy', f'asflags = {ASFLAGS}', '',
         'rule as', '  command = $as $asflags -o $out $in', '  description = as $in', '',
         'rule bin', '  command = $objcopy -I binary -O elf32-tradlittlemips -B mips $in $out',
         '  description = bin $in', '',
         'rule ld', '  command = $ld -EL --no-warn-rwx-segments -T build/eboot.ld -T build/undefined_syms_auto.txt '
         '-T build/undefined_funcs_auto.txt -Map build/eboot.map -o $out', '  description = ld $out', '',
         'rule pack', '  command = $python ../tools/elf_pack.py empacotar $in eboot_layout.json $out',
         '  description = elf_pack $out', '',
         'rule check', '  command = $python ../tools/elf_pack.py conferir $in eboot_layout.json '
         '--original ../base/EBOOT.elf && touch $out', '  description = check $in', '',
         'rule configure', f'  command = {py} configure.py --python {py} --binutils {b}',
         '  generator = 1', '  description = configure', '']
    for o in objetos:
        fonte = o[len('build/'):-len('.o')]
        if fonte.endswith('.s'):
            incbins = re.findall(r'\.incbin "([^"]+)"', open(os.path.join(AQUI, fonte), encoding='utf-8').read())
            dep = (' | ' + ' '.join(incbins)) if incbins else ''
            L.append(f'build {o}: as {fonte}{dep}')
        else:
            L.append(f'build {o}: bin {fonte}')
    L += ['', f'build build/eboot_linked.elf: ld | {" ".join(objetos)} build/eboot.ld',
          'build build/EBOOT.elf: pack build/eboot_linked.elf | eboot_layout.json ../tools/elf_pack.py',
          'build build/check.ok: check build/EBOOT.elf', '',
          'build build.ninja: configure | configure.py ../tools/splat_config.py ../symbols/units.csv '
          '../symbols/eboot.csv ../symbols/ghidra_functions.csv eboot_layout.json', '',
          'default build/check.ok', '']
    with open(os.path.join(AQUI, 'build.ninja'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(L))
    print(f'build.ninja: {len(objetos)} objetos. Agora: ninja -C {os.path.relpath(AQUI)}')


if __name__ == '__main__':
    main()
