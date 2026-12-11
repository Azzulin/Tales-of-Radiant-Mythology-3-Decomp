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
    recortado de dentro do seu bloco; o asm que sobra depois dele continua como `<bloco>_<endereço>`.
    Os dados desse arquivo (`.rodata`, `.data`, `.bss`) também: o gerador lê o objeto compilado e acha no
    original onde eles ficam (T-61); por isso o `configure.py` compila os arquivos antes. Bloco do jogo: `game/blkNN_<endereço>` (NN = número do EBOOT_MAP.md).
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


def objeto_da_unidade(nome, tipo):
    return os.path.join(DECOMP, 'build', 'src', f'{nome}.{tipo}.o')


def dados_das_unidades(unidades, elf_caminho):
    """Onde ficam, no original, os dados de cada arquivo C/C++: [(seção, início, fim, nome)].

    Lê o objeto compilado (`decomp/build/src/...o`, que o `configure.py` compila antes de rodar este
    gerador). `.rodata`/`.data`: o trecho do original cujos bytes são os do objeto (as palavras com
    relocação não entram na comparação), a partir dos endereços dessa seção que o código original do
    mesmo trecho usa. `.bss`: começa no menor desses endereços e tem de cobrir todos.
    """
    import elf_obj
    import unit_map
    elf = unit_map.Elf(elf_caminho)
    out, faltam = [], []
    for ini, fim, tipo, nome in unidades:
        caminho = objeto_da_unidade(nome, tipo)
        if not os.path.exists(caminho):
            faltam.append(nome)
            continue
        obj = elf_obj.Objeto(caminho)
        refs_todos = [a for a, _op in unit_map.referencias(elf, ini, fim - ini)]
        for secao, tam in obj.alocadas():
            if secao == '.text':
                continue
            if secao not in ('.rodata', '.data', '.bss'):
                motivo = (' (constantes float, que o linker mescla entre arquivos: pacote T-62)'
                          if secao.startswith('.rodata.cst') else '')
                sys.exit(f'{nome}: a seção {secao} ({tam} B) ainda não é suportada no build{motivo}')
            lo, hi = elf.secoes[secao]
            refs = sorted({a for a in refs_todos if lo <= a < hi})
            if not refs:
                sys.exit(f'{nome}: o objeto tem {secao} ({tam} B), mas o código original desse trecho não '
                         f'usa nenhum endereço de {secao}')
            if secao == '.bss':
                if refs[-1] >= refs[0] + tam:
                    sys.exit(f'{nome}: o .bss do objeto ({tam} B) não cobre os endereços usados '
                             f'0x{refs[0]:08X}..0x{refs[-1]:08X}')
                out.append((secao, refs[0], refs[0] + tam, nome))
                continue
            dados, masc = obj.mascara(secao)
            achou = None
            for r0 in range(refs[0] - refs[0] % 4, max(lo, refs[-1] - tam + 1) - 1, -4):
                orig = elf.d[r0 - elf.delta:r0 - elf.delta + tam]
                if len(orig) == tam and all(m == 0 or a == b for a, b, m in zip(orig, dados, masc)):
                    achou = r0
                    break
            if achou is None:
                sys.exit(f'{nome}: o {secao} do objeto ({tam} B) não aparece no original perto de '
                         f'0x{refs[0]:08X} (o código compilado usa dados diferentes dos originais)')
            out.append((secao, achou, achou + tam, nome))
    if faltam:
        sys.exit('faltam os objetos compilados de: ' + ', '.join(faltam) +
                 '\nrode python3 decomp/configure.py (ele compila os arquivos C/C++ antes de chamar este gerador)')
    out.sort(key=lambda x: (x[0], x[1]))
    for (s1, a1, b1, n1), (s2, a2, _b2, n2) in zip(out, out[1:]):
        if s1 == s2 and a2 < b1:
            sys.exit(f'os dados {s1} de {n1} e de {n2} se sobrepõem')
    return out


def simbolos_de_fora(unidades, dados, elf_caminho):
    """Endereço de cada símbolo que um arquivo C/C++ usa sem definir: {nome: endereço}.

    O código decompilado chama funções e usa dados pelo nome real (`crypt_argchk`), que o asm ainda
    não tem. O endereço sai do próprio original: em cada relocação do objeto para um símbolo
    indefinido, a instrução (ou a palavra de dado) original no mesmo lugar já tem o valor final; tirando
    o adendo que o objeto traz, sobra o endereço do símbolo. Um nome com dois endereços é erro.
    """
    import elf_obj
    import unit_map
    elf = unit_map.Elf(elf_caminho)
    lugar = {(nome, secao): ini for secao, ini, _f, nome in dados}
    definidos, achados, origem = set(), {}, {}
    objs = []
    for ini, _fim, tipo, nome in unidades:
        obj = elf_obj.Objeto(objeto_da_unidade(nome, tipo))
        objs.append((ini, nome, obj))
        definidos |= {x['nome'] for x in obj.simbolos if x['secao'] != 0 and x['bind'] != 0}

    def anotar(sim, valor, onde):
        valor &= 0xFFFFFFFF
        if sim in achados and achados[sim] != valor:
            sys.exit(f'{sim}: {origem[sim]} dá 0x{achados[sim]:08X}, {onde} dá 0x{valor:08X}')
        achados.setdefault(sim, valor)
        origem.setdefault(sim, onde)

    sext = lambda v: v - 0x10000 if v & 0x8000 else v  # noqa: E731
    for ini, nome, obj in objs:
        for sec in obj.secoes:
            rel = obj.relocs.get(sec['i'])
            if not rel:
                continue
            base = ini if sec['nome'] == '.text' else lugar.get((nome, sec['nome']))
            if base is None:
                continue
            pend = {}
            for off, tipo, k in rel:
                simb = obj.simbolos[k]
                if simb['secao'] != 0 or not simb['nome'] or simb['nome'] in definidos:
                    continue
                sim = simb['nome']
                comp = int.from_bytes(sec['dados'][off:off + 4], 'little')
                orig = elf.u32(base + off)
                onde = f'{nome}+0x{off:X}'
                if tipo == 4:  # R_MIPS_26 (jal/j)
                    alvo = ((base + off + 4) & 0xF0000000) | ((orig & 0x3FFFFFF) << 2)
                    anotar(sim, alvo - ((comp & 0x3FFFFFF) << 2), onde)
                elif tipo == 2:  # R_MIPS_32
                    anotar(sim, orig - comp, onde)
                elif tipo == 5:  # R_MIPS_HI16: espera o LO16 do mesmo símbolo
                    pend.setdefault(sim, []).append((comp, orig))
                elif tipo == 6:  # R_MIPS_LO16
                    for hc, ho in pend.pop(sim, []) or [(None, None)]:
                        if hc is None:
                            continue
                        final = ((ho & 0xFFFF) << 16) + sext(orig & 0xFFFF)
                        adendo = ((hc & 0xFFFF) << 16) + sext(comp & 0xFFFF)
                        anotar(sim, final - adendo, onde)
    return achados


def pedacos(inicio, fim, dados, secao, tipo_asm, nome_asm):
    """Divide [inicio, fim) de uma seção de dados entre o asm e os arquivos C/C++ que têm dados nela:
    [(endereço, tipo, nome)]. Depois de um pedaço C/C++, o asm recomeça no próximo múltiplo de 4: é lá
    que o ld põe o pedaço seguinte (SUBALIGN(4)); o vão fica com o preenchimento do ld (zero)."""
    out, pos = [], inicio
    for s, a, b, nome in dados:
        if s != secao:
            continue
        if a > pos:
            out.append((pos, tipo_asm, nome_asm if pos == inicio else f'{nome_asm}_{pos:08X}'))
        out.append((a, '.' + secao.lstrip('.'), nome))
        pos = (b + 3) & ~3
    if pos < fim:
        out.append((pos, tipo_asm, nome_asm if pos == inicio else f'{nome_asm}_{pos:08X}'))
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


def gerar_yaml(spec, dados=()):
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
        elif n in ('.rodata', '.data'):
            tipo, nome = DADOS[n]
            fim_s = sec[n]['addr'] + sec[n]['tam']
            for a, t, nm in pedacos(sec[n]['addr'], fim_s, dados, n, tipo, nome):
                L.append(f'      - [0x{a - base + 0x1000:X}, {t}, {nm}]')
        elif n in DADOS:
            tipo, nome = DADOS[n]
            L.append(f'      - {{ start: 0x{off(n):X}, type: {tipo}, name: {nome}, linker_section: {n} }}')
    for a, t, nm in pedacos(bss['addr'], bss['addr'] + bss['tam'], dados, '.bss', 'bss', 'bss'):
        L.append(f'      - {{ start: 0x{fim_arq:X}, type: {t}, vram: 0x{a:08X}, name: {nm} }}')
    L += ['  - name: tail', '    type: bin', f'    start: 0x{fim_arq:X}', f'  - [0x{spec["tamanho"]:X}]', '']
    return '\n'.join(L)


def gerar_yaml_esperado(spec, dados=()):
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
    # os dados de cada arquivo, com o mesmo nome: o objeto de referência leva código e dados, para o
    # objdiff comparar as relocações (uma tabela de switch, uma string) com o que o C/C++ compila
    pos = fim_txt
    fim_img = max(s['addr'] + s['tam'] for s in spec['secoes'] if s['tipo'] != 8) - base + 0x1000
    for secao, tipo, tipo_bin in (('.rodata', 'rodata', 'rodatabin'), ('.data', 'data', 'databin')):
        for _s, a, b, nome in sorted(x for x in dados if x[0] == secao):
            if off(a) > pos:
                L.append(f'      - [0x{pos:X}, {tipo_bin}, rest_{pos:06X}]')
            L.append(f'      - [0x{off(a):X}, {tipo}, {nome}]')
            pos = off((b + 3) & ~3)
    if pos < fim_img:
        L.append(f'      - [0x{pos:X}, databin, rest_{pos:06X}]')
    L += ['  - name: rest', '    type: bin', f'    start: 0x{fim_img:X}', f'  - [0x{spec["tamanho"]:X}]', '']
    return '\n'.join(L)


def gerar_simbolos(elf_caminho, de_fora=None):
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
    # nomes reais que os arquivos C/C++ usam (tools/splat_config.py: simbolos_de_fora)
    reais = {va: n for n, va in (de_fora or {}).items() if SIMBOLO_OK.match(n) and not PROVISORIO.match(n)}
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
        if PROVISORIO.match(nome) and va in reais:  # nome real vindo de um arquivo C/C++ do build
            nome = reais[va]
        if PROVISORIO.match(nome) or not SIMBOLO_OK.match(nome) or nome in usados:
            nome = f'func_{va:08X}'
        usados.add(nome)
        tam = ''
        if va in exatos:
            tam = f' size:0x{exatos[va]:X}'
        elif prox is not None and (lo_t <= va < hi_t) == (lo_t <= prox <= hi_t):
            tam = f' size:0x{prox - va:X}'
        L.append(f'{nome} = 0x{va:08X}; // type:func{tam}')
    L.append('// Rótulos de dado verificados (symbols/eboot.csv); o nome real de um arquivo C/C++ do build')
    L.append('// substitui o provisório (ex.: a vtable exportada alfa_947CEE69 é _ZTV11Unk08B2E8D0).')
    inicios_set = set(inicios)
    feitos = set()
    for va, (nome, tipo) in sorted(nomes.items()):
        if tipo != 'dado':
            continue
        if PROVISORIO.match(nome) and va in reais and va not in inicios_set:
            nome = reais[va]
        if SIMBOLO_OK.match(nome) and nome not in usados:
            usados.add(nome)
            feitos.add(va)
            L.append(f'{nome} = 0x{va:08X};')
    L.append('// Dados com nome real usado por um arquivo C/C++ do build (uma vtable `_ZTV…`, um global).')
    for va, n in sorted(reais.items()):
        if va not in inicios_set and va not in feitos and n not in usados:
            usados.add(n)
            L.append(f'{n} = 0x{va:08X};')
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
    unidades = unidades_de_fonte()
    dados = dados_das_unidades(unidades, a.elf)
    de_fora = simbolos_de_fora(unidades, dados, a.elf)
    yaml = gerar_yaml(spec, dados)
    simbolos, nf, nt = gerar_simbolos(a.elf, de_fora)
    n_asm = sum(1 for ln in yaml.splitlines() if ', asm, ' in ln or 'type: asm' in ln)
    print(f'rm3.yaml: {n_asm} arquivos de asm; symbol_addrs.txt: {nf} funções, {nt} tabelas de switch; '
          f'dados de arquivos C/C++: {len(dados)} trechos; símbolos usados pelo nome real: {len(de_fora)}')
    for secao, ini, fim, nome in dados:
        print(f'  {nome}: {secao} 0x{ini:08X}-0x{fim:08X} ({fim - ini} B)')
    if a.aplicar:
        os.makedirs(DECOMP, exist_ok=True)
        with open(os.path.join(DECOMP, 'rm3.yaml'), 'w', encoding='utf-8', newline='\n') as f:
            f.write(yaml)
        with open(os.path.join(DECOMP, 'symbol_addrs.txt'), 'w', encoding='utf-8', newline='\n') as f:
            f.write(simbolos)
        os.makedirs(os.path.join(DECOMP, 'build'), exist_ok=True)
        with open(os.path.join(DECOMP, 'build', 'undefined_syms_src.txt'), 'w', encoding='utf-8', newline='\n') as f:
            f.write('/* Gerado por tools/splat_config.py: símbolos que os arquivos C/C++ usam pelo nome real, com o\n'
                    ' * endereço que o próprio original dá no mesmo lugar (fora do git). */\n')
            for sim, va in sorted(de_fora.items(), key=lambda x: x[1]):
                f.write(f'{sim} = 0x{va:08X};\n')
        esperado = gerar_yaml_esperado(spec, dados)
        caminho = os.path.join(DECOMP, 'rm3_expected.yaml')
        if esperado:
            with open(caminho, 'w', encoding='utf-8', newline='\n') as f:
                f.write(esperado)
        elif os.path.exists(caminho):
            os.remove(caminho)
        print('gravados decomp/rm3.yaml e decomp/symbol_addrs.txt')


if __name__ == '__main__':
    main()
