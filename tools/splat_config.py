#!/usr/bin/env python3
"""Gera a configuração do splat do EBOOT: decomp/rm3.yaml e decomp/symbol_addrs.txt (T-50).

Só biblioteca padrão. Lê `symbols/units.csv` (os blocos do EBOOT_MAP.md), `symbols/ghidra_functions.csv`,
`symbols/eboot.csv`, `decomp/eboot_layout.json` (as seções do ELF, de `tools/elf_pack.py extrair`) e o
`base/EBOOT.elf` (para as tabelas de `switch`, pelo `tools/unit_map.py`).

    py -3 -X utf8 tools/splat_config.py            # mostra o que geraria
    py -3 -X utf8 tools/splat_config.py --aplicar  # grava decomp/rm3.yaml e decomp/symbol_addrs.txt

Divisão:
  - `.text`: um arquivo por bloco do mapa (de fim de arquivo exato a fim de arquivo exato: nunca corta um
    arquivo-fonte ao meio). Cada arquivo C/C++ listado em `progress/decompiled.csv` (em `decomp/src/`) é
    recortado de dentro do seu bloco; o asm que sobra depois dele continua como `<bloco>_<endereço>`. Bloco do jogo: `game/blkNN_<endereço>` (NN = número do EBOOT_MAP.md).
    Bloco de biblioteca com um objeto só: `lib/<biblioteca>/<objeto>`; com vários ou nenhum:
    `lib/<região>/blk_<endereço>`.
  - `.init`, `.fini`, `.sceStub.text`: asm na seção de mesmo nome.
  - tabelas do PSP (`.lib.ent*`, `.lib.stub*`, `.rodata.sce*`), `.eh_frame` e `.gcc_except_table`: binário
    por enquanto (bytes do jogo em `decomp/assets/`, fora do git).
  - `.rodata`, `.data`, `.ctors`, `.dtors`, `.jcr`: dados por seção; `.bss` inteiro.
O asm, os binários e o linker script que o splat gera ficam fora do git (são dados do jogo).
"""
import argparse
import csv
import json
import os
import re
import sys

RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
DECOMP = os.path.join(RAIZ, 'decomp')
sys.path.insert(0, os.path.join(RAIZ, 'tools'))

PROVISORIO = re.compile(r'^(FUN_|func_|alfa_[0-9A-F]{8}$|prx_|libc_[0-9A-F]{8}$)')
SIMBOLO_OK = re.compile(r'^[A-Za-z_.$][A-Za-z0-9_.$]*$')
# seções que viram binário (incbin) por enquanto: tabelas do PSP e de exceção
BINARIAS = {'.lib.ent.top': 'lib_ent_top', '.lib.ent': 'lib_ent', '.lib.ent.btm': 'lib_ent_btm',
            '.lib.stub.top': 'lib_stub_top', '.lib.stub': 'lib_stub', '.lib.stub.btm': 'lib_stub_btm',
            '.rodata.sceModuleInfo': 'sce_module_info', '.rodata.sceResident': 'sce_resident',
            '.rodata.sceNid': 'sce_nid', '.eh_frame': 'eh_frame', '.gcc_except_table': 'gcc_except_table'}
DADOS = {'.rodata': ('rodata', 'rodata'), '.data': ('data', 'data'), '.ctors': ('data', 'ctors'),
         '.dtors': ('data', 'dtors'), '.jcr': ('data', 'jcr')}


def ler_csv(caminho):
    with open(caminho, encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def nome_arquivo(s):
    s = re.sub(r'\.(o|c|cpp)$', '', s)
    s = s.replace('+', 'x')
    return re.sub(r'[^A-Za-z0-9_/.-]', '_', s)


def blocos_de_texto(layout_base):
    """[(offset no arquivo, nome)] dos blocos do units.csv."""
    out = []
    n_jogo = 0
    for r in ler_csv(os.path.join(RAIZ, 'symbols', 'units.csv')):
        ini = int(r['inicio'], 16)
        arquivos = [a for a in r['arquivos'].split(';') if a]
        regiao = r['regiao']
        if regiao.startswith('game'):
            n_jogo += 1
            nome = f'game/blk{n_jogo:02d}_{ini:08X}'
        else:
            lib = re.split(r'\+(?=lib|game|unknown)', regiao)[0]  # "libstdc+++libsupc++" -> libstdc++
            lib = 'unassigned' if lib == 'unknown' else lib.replace('+', 'x')  # libstdc++ -> libstdcxx
            if len(arquivos) == 1:
                obj = arquivos[0].split(' ', 1)[-1]  # "libc memcpy.o" -> memcpy.o
                if obj.startswith('src/'):
                    obj = obj[4:]
                nome = f'lib/{lib}/{nome_arquivo(obj)}'
            else:
                nome = f'lib/{lib}/blk_{ini:08X}'
        out.append((ini - layout_base + 0x1000, nome, ini))
    nomes = [n for _o, n, _i in out]
    repetidos = {n for n in nomes if nomes.count(n) > 1}
    return [(o, f'{n}_{i:08X}' if n in repetidos else n) for o, n, i in out]


def unidades_de_fonte():
    """Arquivos C/C++ do build, de `progress/decompiled.csv`: [(início, fim, tipo, nome)].

    Só entram linhas cujo arquivo está em `decomp/src/`. As funções de um arquivo têm de ser
    vizinhas (cada uma começa onde a anterior termina): o arquivo vira um trecho contínuo do `.text`.
    """
    por_arquivo = {}
    for r in ler_csv(os.path.join(RAIZ, 'progress', 'decompiled.csv')):
        arq = r['arquivo'].replace('\\', '/')
        if arq.startswith('decomp/src/'):
            por_arquivo.setdefault(arq, []).append((int(r['vaddr'], 16), int(r['bytes'])))
    out = []
    for arq, fs in por_arquivo.items():
        fs.sort()
        for (a, n), (b, _m) in zip(fs, fs[1:]):
            if a + n != b:
                sys.exit(f'{arq}: as funções 0x{a:08X} (+{n}) e 0x{b:08X} não são vizinhas')
        rel, ext = os.path.splitext(arq[len('decomp/src/'):])
        if ext not in ('.c', '.cpp'):
            sys.exit(f'{arq}: extensão desconhecida')
        out.append((fs[0][0], fs[-1][0] + fs[-1][1], ext[1:], rel))
    out.sort()
    for (a, b, _t, n1), (c, _d, _u, n2) in zip(out, out[1:]):
        if c < b:
            sys.exit(f'{n1} e {n2} se sobrepõem')
    return out


def subsegmentos_de_texto(base):
    """Os blocos do mapa, com cada arquivo de fonte recortado de dentro do seu bloco:
    [(offset no arquivo, tipo, nome)]. O asm que sobra depois de um recorte continua com o nome do
    bloco e o endereço onde recomeça."""
    blocos = blocos_de_texto(base)  # [(offset, nome)]
    va = lambda o: o - 0x1000 + base  # noqa: E731
    marcas = {o: ('asm', nome) for o, nome in blocos}
    inicios = [o for o, _n in blocos]
    for ini, fim, tipo, nome in unidades_de_fonte():
        o_ini, o_fim = ini - base + 0x1000, fim - base + 0x1000
        k = max(i for i, o in enumerate(inicios) if o <= o_ini)
        prox = inicios[k + 1] if k + 1 < len(inicios) else None
        if prox is not None and o_fim > prox:
            sys.exit(f'{nome}: atravessa o fim de arquivo exato em 0x{va(prox):08X} (EBOOT_MAP.md)')
        bloco = blocos[k][1]
        marcas[o_ini] = (tipo, nome)
        if o_fim != prox and o_fim not in marcas:
            prefixo = re.sub(r'_[0-9A-F]{8}$', '', bloco)
            marcas[o_fim] = ('asm', f'{prefixo}_{fim:08X}')
    return [(o, t, n) for o, (t, n) in sorted(marcas.items())]


def gerar_yaml(spec):
    sec = {s['nome']: s for s in spec['secoes']}
    base = sec['.init']['addr']
    off = lambda nome: sec[nome]['addr'] - base + 0x1000  # noqa: E731
    bss = sec['.bss']
    fim_arq = max(s['addr'] + s['tam'] for s in spec['secoes'] if s['tipo'] != 8) - base + 0x1000
    L = ['# Gerado por tools/splat_config.py --aplicar. Não editar à mão: mude o gerador ou o EBOOT_MAP.md.',
         'name: Tales of the World Radiant Mythology 3 EBOOT (NPJH50353)',
         f'sha1: {spec["sha1"]}',
         'options:',
         '  basename: eboot',
         '  target_path: ../base/EBOOT.elf',
         '  base_path: .',
         '  platform: psp',
         '  compiler: GCC',
         '  asm_path: asm',
         '  asset_path: assets',
         '  src_path: src',
         '  build_path: build',
         '  ld_script_path: build/eboot.ld',
         '  symbol_addrs_path: symbol_addrs.txt',
         '  undefined_funcs_auto_path: build/undefined_funcs_auto.txt',
         '  undefined_syms_auto_path: build/undefined_syms_auto.txt',
         '  section_order: [".text", ".rodata", ".data", ".bss"]',
         '  # o build tem de reproduzir cada endereço: nada de alinhar além do que o original alinha',
         '  subalign: 4',
         '  ld_align_section_vram_end: False',
         '  ld_align_segment_vram_end: False',
         '  # binutils com -march=allegrex (32 bits): sem `.set gp=64`',
         '  add_set_gp_64: False',
         '  gp_value: 0',
         f'  global_vram_start: 0x{base:08X}',
         f'  global_vram_end: 0x{bss["addr"] + bss["tam"]:08X}',
         '  # strings ficam como .word por enquanto: o texto tem EUC-JP e Shift-JIS misturados',
         '  rodata_string_guesser_level: 0',
         '  data_string_guesser_level: 0',
         'segments:',
         '  - name: header',
         '    type: bin',
         '    start: 0x0',
         '  - name: main',
         '    type: code',
         f'    start: 0x{off(".init"):X}',
         f'    vram: 0x{base:08X}',
         f'    bss_size: 0x{bss["tam"]:X}',
         '    subsegments:',
         f'      - {{ start: 0x{off(".init"):X}, type: asm, name: init, linker_section: .init }}']
    for o, tipo, nome in subsegmentos_de_texto(base):
        L.append(f'      - [0x{o:X}, {tipo}, {nome}]')
    L.append(f'      - {{ start: 0x{off(".fini"):X}, type: asm, name: fini, linker_section: .fini }}')
    L.append(f'      - {{ start: 0x{off(".sceStub.text"):X}, type: asm, name: sce_stub, '
             f'linker_section: .sceStub.text }}')
    for s in spec['secoes']:
        n = s['nome']
        if n in BINARIAS:
            tipo = 'databin' if s['flags'] & 1 else 'rodatabin'  # SHF_WRITE
            L.append(f'      - {{ start: 0x{off(n):X}, type: {tipo}, name: {BINARIAS[n]}, linker_section: {n} }}')
        elif n in DADOS:
            tipo, nome = DADOS[n]
            extra = '' if n in ('.rodata', '.data') else f', linker_section: {n}'
            L.append(f'      - {{ start: 0x{off(n):X}, type: {tipo}, name: {nome}{extra} }}')
    L.append(f'      - {{ start: 0x{fim_arq:X}, type: bss, vram: 0x{bss["addr"]:08X}, name: bss }}')
    L += ['  - name: tail', '    type: bin', f'    start: 0x{fim_arq:X}', f'  - [0x{spec["tamanho"]:X}]', '']
    return '\n'.join(L)


def gerar_yaml_esperado(spec):
    """decomp/rm3_expected.yaml (fora do git): só os trechos que viraram C/C++, em asm, para o objdiff ter o
    objeto original de cada um (T-53). O resto do `.text` e os dados ficam em binário, então o splat é
    rápido. Devolve None se ainda não há nenhum arquivo de fonte."""
    unidades = unidades_de_fonte()
    if not unidades:
        return None
    sec = {s['nome']: s for s in spec['secoes']}
    base = sec['.init']['addr']
    off = lambda va: va - base + 0x1000  # noqa: E731
    fim_txt = off(sec['.fini']['addr'])  # o .text termina onde o .fini começa
    L = ['# Gerado por tools/splat_config.py --aplicar (fora do git). Só serve ao objdiff: o asm original',
         '# de cada arquivo C/C++ do build, montado à parte como objeto de referência.',
         'name: RM3 EBOOT, objetos esperados',
         f'sha1: {spec["sha1"]}',
         'options:',
         '  basename: eboot_expected',
         '  target_path: ../base/EBOOT.elf',
         '  base_path: .',
         '  platform: psp',
         '  compiler: GCC',
         '  asm_path: build/expected/asm',
         '  asset_path: build/expected/assets',
         '  src_path: src',
         '  build_path: build/expected',
         '  ld_script_path: build/expected/eboot.ld',
         '  symbol_addrs_path: symbol_addrs.txt',
         '  undefined_funcs_auto_path: build/expected/undefined_funcs_auto.txt',
         '  undefined_syms_auto_path: build/expected/undefined_syms_auto.txt',
         '  add_set_gp_64: False',
         '  gp_value: 0',
         f'  global_vram_start: 0x{base:08X}',
         f'  global_vram_end: 0x{sec[".bss"]["addr"] + sec[".bss"]["tam"]:08X}',
         'segments:',
         '  - name: header',
         '    type: bin',
         '    start: 0x0',
         '  - name: main',
         '    type: code',
         '    start: 0x1000',
         f'    vram: 0x{base:08X}',
         '    subsegments:']
    pos = 0x1000
    for ini, fim, _tipo, nome in unidades:
        if off(ini) > pos:
            L.append(f'      - [0x{pos:X}, textbin, rest_{pos:06X}]')
        L.append(f'      - [0x{off(ini):X}, asm, {nome}]')
        pos = off(fim)
    if pos < fim_txt:
        L.append(f'      - [0x{pos:X}, textbin, rest_{pos:06X}]')
    L += ['  - name: rest', '    type: bin', f'    start: 0x{fim_txt:X}', f'  - [0x{spec["tamanho"]:X}]', '']
    return '\n'.join(L)


def gerar_simbolos(elf_caminho):
    """symbol_addrs.txt: funções (início, tamanho até a próxima, nome verificado se houver),
    rótulos de dado do eboot.csv e as tabelas de switch achadas pelo unit_map."""
    import unit_map
    nomes = {}
    for r in ler_csv(os.path.join(RAIZ, 'symbols', 'eboot.csv')):
        nomes[int(r['vaddr'], 16)] = (r['nome'], r['tipo'])
    funcs = sorted((int(r['vaddr'], 16), r['nome'])
                   for r in ler_csv(os.path.join(RAIZ, 'symbols', 'ghidra_functions.csv')))
    elf = unit_map.Elf(elf_caminho)
    lo_t, hi_t = elf.secoes['.text']
    m = unit_map.Mapa(elf)
    # os `_GLOBAL__I_`/`_D_` que o Ghidra não criou (só o .ctors/.dtors aponta para eles)
    funcs = sorted(funcs + [(va, f'FUN_{va:08x}') for va in m.ctor_sem_funcao])
    # tamanho exato das funções decompiladas (o C/C++ já provou onde cada uma termina)
    exatos = {int(r['vaddr'], 16): int(r['bytes'])
              for r in ler_csv(os.path.join(RAIZ, 'progress', 'decompiled.csv'))}
    L = ['// Gerado por tools/splat_config.py --aplicar a partir de symbols/. Não editar à mão.',
         '// Funções: início e tamanho até a próxima (lista do Ghidra), ou o tamanho exato das que já',
         '// estão em C/C++ (progress/decompiled.csv); nome só quando verificado.']
    usados = set()
    inicios = [va for va, _n in funcs]
    for k, (va, nome_g) in enumerate(funcs):
        prox = inicios[k + 1] if k + 1 < len(inicios) else None
        nome = nomes.get(va, (nome_g, 'func'))[0]
        if PROVISORIO.match(nome) or not SIMBOLO_OK.match(nome) or nome in usados:
            nome = f'func_{va:08X}'
        usados.add(nome)
        tam = ''
        if va in exatos:
            tam = f' size:0x{exatos[va]:X}'
        elif prox is not None and (lo_t <= va < hi_t) == (lo_t <= prox <= hi_t):
            tam = f' size:0x{prox - va:X}'
        L.append(f'{nome} = 0x{va:08X}; // type:func{tam}')
    L.append('// Rótulos de dado verificados (symbols/eboot.csv).')
    for va, (nome, tipo) in sorted(nomes.items()):
        if tipo == 'dado' and SIMBOLO_OK.match(nome) and nome not in usados:
            usados.add(nome)
            L.append(f'{nome} = 0x{va:08X};')
    L.append('// Tabelas de switch (tools/unit_map.py): entradas que apontam para dentro da função dona.')
    for a, i in sorted(m.tabelas.items()):
        lo, hi = m.funcs[i][0], m.funcs[i][0] + m.funcs[i][2]
        n = 0
        while n < 512 and lo <= elf.u32(a + 4 * n) < hi:
            n += 1
        L.append(f'jtbl_{a:08X} = 0x{a:08X}; // type:jtbl size:0x{4 * n:X}')
    return '\n'.join(L) + '\n', len(funcs), len(m.tabelas)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--elf', default=os.path.join(RAIZ, 'base', 'EBOOT.elf'))
    ap.add_argument('--aplicar', action='store_true', help='grava decomp/rm3.yaml e decomp/symbol_addrs.txt')
    a = ap.parse_args()
    spec = json.load(open(os.path.join(DECOMP, 'eboot_layout.json'), encoding='utf-8'))
    for s in spec['secoes']:
        s['addr'], s['tam'] = int(s['addr'], 16), int(s['tam'], 16)
    import hashlib
    spec['sha1'] = hashlib.sha1(open(a.elf, 'rb').read()).hexdigest()
    yaml = gerar_yaml(spec)
    simbolos, nf, nt = gerar_simbolos(a.elf)
    n_asm = sum(1 for ln in yaml.splitlines() if ', asm, ' in ln or 'type: asm' in ln)
    print(f'rm3.yaml: {n_asm} arquivos de asm; symbol_addrs.txt: {nf} funções, {nt} tabelas de switch')
    if a.aplicar:
        os.makedirs(DECOMP, exist_ok=True)
        with open(os.path.join(DECOMP, 'rm3.yaml'), 'w', encoding='utf-8', newline='\n') as f:
            f.write(yaml)
        with open(os.path.join(DECOMP, 'symbol_addrs.txt'), 'w', encoding='utf-8', newline='\n') as f:
            f.write(simbolos)
        esperado = gerar_yaml_esperado(spec)
        caminho = os.path.join(DECOMP, 'rm3_expected.yaml')
        if esperado:
            with open(caminho, 'w', encoding='utf-8', newline='\n') as f:
                f.write(esperado)
        elif os.path.exists(caminho):
            os.remove(caminho)
        print('gravados decomp/rm3.yaml e decomp/symbol_addrs.txt')


if __name__ == '__main__':
    main()
