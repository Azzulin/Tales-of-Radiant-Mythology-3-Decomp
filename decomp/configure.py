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
import json
import os
import re
import shlex
import subprocess
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
ASFLAGS = '-march=allegrex -mabi=32 -EL -G0 -no-pad-sections -I include'
# flags do psp-gcc 1.7.1 por origem do fonte (o primeiro prefixo que casar vale)
CFLAGS = [
    ('src/lib/', {'.c': '-O3 -G0', '.cpp': '-O3 -G0'}),                    # bibliotecas de terceiros (P-101)
    ('src/', {'.c': '-O2 -G0', '.cpp': '-O2 -G0 -fno-exceptions -fno-rtti'}),  # código do jogo (P-102)
]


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
    # prepara os links do montador da Sony (o psp_cc.sh usa; uma vez só, nunca em paralelo)
    rodar(['bash', '-c', f'source {shlex.quote(os.path.join(RAIZ, "experiments", "compiler", "compilers.sh"))}'])
    if not a.sem_split:
        rodar([a.python, os.path.join(RAIZ, 'tools', 'splat_config.py'), '--aplicar'])
        rodar([a.python, '-m', 'splat', 'split', 'rm3.yaml'])
        rodar([a.python, os.path.join(RAIZ, 'tools', 'vfpu_words.py'), 'asm'])
        if os.path.exists(os.path.join(AQUI, 'rm3_expected.yaml')):  # objetos de referência do objdiff (T-53)
            rodar([a.python, '-m', 'splat', 'split', 'rm3_expected.yaml'])
            rodar([a.python, os.path.join(RAIZ, 'tools', 'vfpu_words.py'), 'build/expected/asm'])

    ld = open(os.path.join(AQUI, 'build', 'eboot.ld'), encoding='utf-8').read()
    objetos = list(dict.fromkeys(re.findall(r'(build/\S+?\.o)\(', ld)))
    py = shlex.quote(a.python)
    b = a.binutils
    L = ['# Gerado por configure.py. Não editar à mão.', '',
         f'python = {py}', f'as = {b}as', f'ld = {b}ld', f'objcopy = {b}objcopy', f'asflags = {ASFLAGS}', '',
         'rule as', '  command = $as $asflags -o $out $in', '  description = as $in', '',
         'rule bin', '  command = $objcopy -I binary -O elf32-tradlittlemips -B mips $in $out',
         '  description = bin $in', '',
         'rule cc', '  command = bash ../tools/psp_cc.sh $out $in $cflags', '  description = cc $in', '',
         'rule ld', '  command = $ld -EL --no-warn-rwx-segments --no-warn-mismatch -T build/eboot.ld -T undefined_syms.txt '
         '-T build/undefined_syms_auto.txt '
         '-T build/undefined_funcs_auto.txt -Map build/eboot.map -o $out', '  description = ld $out', '',
         'rule pack', '  command = $python ../tools/elf_pack.py empacotar $in eboot_layout.json $out',
         '  description = elf_pack $out', '',
         'rule check', '  command = $python ../tools/elf_pack.py conferir $in eboot_layout.json '
         '--original ../base/EBOOT.elf && touch $out', '  description = check $in', '',
         'rule configure', f'  command = {py} configure.py --python {py} --binutils {b}',
         '  generator = 1', '  description = configure', '']
    cabecalhos = sorted(os.path.relpath(os.path.join(p, n), AQUI).replace(os.sep, '/')
                        for p, _d, ns in os.walk(os.path.join(AQUI, 'include')) for n in ns if n.endswith('.h')
                        and n != 'include_asm.h')
    fontes_c = 0
    for o in objetos:
        fonte = o[len('build/'):-len('.o')]
        if not fonte.endswith(('.s', '.c', '.cpp')) and fonte.startswith('src/'):
            fonte = next((fonte + e for e in ('.cpp', '.c') if os.path.exists(os.path.join(AQUI, fonte + e))), fonte)
        if fonte.endswith(('.c', '.cpp')):
            ext = os.path.splitext(fonte)[1]
            flags = next(f[ext] for pre, f in CFLAGS if fonte.startswith(pre))
            dep = ' | ' + ' '.join(cabecalhos + ['../tools/psp_cc.sh', '../tools/elf_fix_symtab.py'])
            L.append(f'build {o}: cc {fonte}{dep}')
            L.append(f'  cflags = {flags}')
            fontes_c += 1
        elif fonte.endswith('.s'):
            incbins = re.findall(r'\.incbin "([^"]+)"', open(os.path.join(AQUI, fonte), encoding='utf-8').read())
            dep = (' | ' + ' '.join(incbins)) if incbins else ''
            L.append(f'build {o}: as {fonte}{dep}')
        else:
            L.append(f'build {o}: bin {fonte}')
    # objdiff (T-53): para cada arquivo C/C++, o objeto compilado (base) contra o asm original (target)
    apelidos = dict(re.findall(r'^\s*(func_[0-9A-F]{8})\s*=\s*([A-Za-z_][\w.$]*)\s*;',
                               open(os.path.join(AQUI, 'undefined_syms.txt'), encoding='utf-8').read(), re.M))
    unidades, esperados = [], []
    for o in objetos:
        fonte = o[len('build/'):-len('.o')]
        if not fonte.startswith('src/') or not fonte.endswith(('.c', '.cpp')):
            continue
        nome = os.path.splitext(fonte[len('src/'):])[0]
        asm = f'build/expected/asm/{nome}.s'
        if not os.path.exists(os.path.join(AQUI, asm)):
            continue
        alvo = f'build/expected/obj/{nome}.o'
        L.append(f'build {alvo}: as {asm}')
        esperados.append(alvo)
        simbolos = set(re.findall(r'glabel (\S+)', open(os.path.join(AQUI, asm), encoding='utf-8').read()))
        unidades.append({'name': nome, 'target_path': alvo, 'base_path': o,
                         'metadata': {'source_path': f'decomp/{fonte}', 'progress_categories': [nome.split('/')[0]]},
                         'symbol_mappings': {t: b for t, b in apelidos.items() if t in simbolos}})
    with open(os.path.join(AQUI, 'objdiff.json'), 'w', encoding='utf-8', newline='\n') as f:
        json.dump({'$schema': 'https://raw.githubusercontent.com/encounter/objdiff/main/config.schema.json',
                   'custom_make': 'ninja', 'build_target': True, 'build_base': True,
                   'watch_patterns': ['*.c', '*.cpp', '*.h'], 'units': unidades}, f, indent=2)
        f.write('\n')
    L += ['', f'build build/expected.ok: phony {" ".join(esperados)}' if esperados else '',
          f'build build/eboot_linked.elf: ld | {" ".join(objetos)} build/eboot.ld undefined_syms.txt',
          'build build/EBOOT.elf: pack build/eboot_linked.elf | eboot_layout.json ../tools/elf_pack.py',
          'build build/check.ok: check build/EBOOT.elf', '',
          'build build.ninja: configure | configure.py ../tools/splat_config.py ../symbols/units.csv '
          '../symbols/eboot.csv ../symbols/ghidra_functions.csv ../progress/decompiled.csv eboot_layout.json', '',
          'default build/check.ok' + (' build/expected.ok' if esperados else ''), '']
    with open(os.path.join(AQUI, 'build.ninja'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(L))
    print(f'build.ninja: {len(objetos)} objetos ({fontes_c} de C/C++); objdiff.json: {len(unidades)} unidades. '
          f'Agora: ninja -C {os.path.relpath(AQUI)}')


if __name__ == '__main__':
    main()
