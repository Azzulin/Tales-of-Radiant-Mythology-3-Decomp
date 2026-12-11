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

    Só entram linhas cujo arquivo está em `decomp/src/` e cujo endereço está no `.text` (uma linha fora
    dele ancora dados: `ancoras_de_dados`). As funções de um arquivo têm de ser vizinhas (cada uma começa
    onde a anterior termina): o arquivo vira um trecho contínuo do `.text`.
    """
    por_arquivo = {}
    lo, hi = faixa_do_texto()
    for arq, va, n in linhas_de_fonte():
        if lo <= va < hi:
            por_arquivo.setdefault(arq, []).append((va, n))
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


def linhas_de_fonte():
    """As linhas do `progress/decompiled.csv` de arquivos em `decomp/src/`: [(arquivo, endereço, bytes)]."""
    out = []
    for r in ler_csv(os.path.join(RAIZ, 'progress', 'decompiled.csv')):
        arq = r['arquivo'].replace('\\', '/')
        if arq.startswith('decomp/src/'):
            out.append((arq, int(r['vaddr'], 16), int(r['bytes'])))
    return out


def faixa_do_texto():
    """[início, fim) do `.text` (decomp/eboot_layout.json)."""
    spec = json.load(open(os.path.join(DECOMP, 'eboot_layout.json'), encoding='utf-8'))
    t = next(s for s in spec['secoes'] if s['nome'] == '.text')
    return int(t['addr'], 16), int(t['addr'], 16) + int(t['tam'], 16)


def ancoras_de_dados():
    """Linhas do `progress/decompiled.csv` fora do `.text` (T-63): cada uma dá o endereço e o tamanho de uma
    seção de dados (`.rodata`, `.data`, `.bss`) de um arquivo C/C++ que o código não usa, ou de um arquivo
    só de dados (uma tabela de descritores, por exemplo), que não tem código para pôr os dados no lugar.
    {nome da unidade: (tipo, [(endereço, bytes)])}."""
    lo, hi = faixa_do_texto()
    out = {}
    for arq, va, n in linhas_de_fonte():
        if not lo <= va < hi:
            rel, ext = os.path.splitext(arq[len('decomp/src/'):])
            out.setdefault(rel, (ext[1:], []))[1].append((va, n))
    return out


def objeto_da_unidade(nome, tipo):
    return os.path.join(DECOMP, 'build', 'src', f'{nome}.{tipo}.o')


def relocacoes(obj, sec, base, elf):
    """Cada relocação da seção `sec` do objeto, com o valor final que o original tem no mesmo lugar (a
    seção está em `base` no EBOOT): [(símbolo, adendo, valor final, offset)] (tools/elf_obj.py)."""
    import elf_obj
    return [(obj.simbolos[k], adendo, final, off)
            for k, adendo, final, off in elf_obj.relocacoes(obj, sec, base, elf.u32)]


def analisar_unidades(unidades, elf_caminho, ancoras=None):
    """O que cada arquivo C/C++ do build precisa do original (T-61, T-62, T-63).

    Lê o objeto compilado (`decomp/build/src/...o`, que o `configure.py` compila antes) e, por cada
    relocação, o valor final que o original tem no mesmo lugar:
      - símbolo indefinido: o endereço dele (o C chama `crypt_argchk`, usa uma vtable, um global);
      - símbolo de uma seção de dados do próprio objeto: onde essa seção começa no original. `.rodata` e
        `.data` são conferidos byte a byte (palavras com relocação não contam); `.bss` cobre o que o
        código usa;
      - `.ctors`/`.dtors`: cada entrada tem de apontar para uma função do arquivo e existir no original
        (a tabela continua no asm; a cópia do objeto é descartada).
    Uma seção de dados que o código não usa (ou de um arquivo só de dados) fica onde a âncora dela diz
    (`ancoras`, de `ancoras_de_dados`). Quando o código de outro arquivo usa um dado assim pelo nome, o
    endereço que o original dá nesse uso tem de ser o da âncora.
    Devolve (dados, de_fora, nomes_func, locais):
      dados       [(seção, início, fim, unidade)]
      de_fora     {nome: endereço} dos símbolos que os arquivos usam sem definir
      nomes_func  {endereço: nome} das funções globais que os arquivos definem (o asm usa esse nome)
      locais      {unidade: {endereço: nome}} das funções locais (static, `_GLOBAL__I_`)
    """
    import elf_obj
    import unit_map
    elf = unit_map.Elf(elf_caminho)
    ancoras = ancoras or {}
    com_codigo = {nome for _i, _f, _t, nome in unidades}
    objs, faltam = [], []
    for ini, fim, tipo, nome in list(unidades) + [(None, None, t, n) for n, (t, _a) in sorted(ancoras.items())
                                                  if n not in com_codigo]:
        caminho = objeto_da_unidade(nome, tipo)
        if not os.path.exists(caminho):
            faltam.append(nome)
        else:
            objs.append((ini, fim, nome, elf_obj.Objeto(caminho)))
    if faltam:
        sys.exit('faltam os objetos compilados de: ' + ', '.join(faltam) +
                 '\nrode python3 decomp/configure.py (ele compila os arquivos C/C++ antes de chamar este gerador)')
    definidos = set()
    for _i, _f, _n, obj in objs:
        definidos |= {x['nome'] for x in obj.simbolos if x['secao'] != 0 and x['bind'] != 0}

    dados, de_fora, origem, nomes_func, locais, dados_def = [], {}, {}, {}, {}, {}
    usos = []  # (nome, endereço no original, onde) de cada símbolo que um arquivo usa sem definir

    def anotar(sim, valor, onde):
        valor &= 0xFFFFFFFF
        if sim in de_fora and de_fora[sim] != valor:
            sys.exit(f'{sim}: {origem[sim]} dá 0x{de_fora[sim]:08X}, {onde} dá 0x{valor:08X}')
        de_fora.setdefault(sim, valor)
        origem.setdefault(sim, onde)

    def de_fora_de(rels, nome):
        for simb, adendo, final, off in rels:
            if simb['secao'] == 0 and simb['nome']:
                usos.append((simb['nome'], (final - adendo) & 0xFFFFFFFF, f'{nome}+0x{off:X}'))
                if simb['nome'] not in definidos:
                    anotar(simb['nome'], final - adendo, f'{nome}+0x{off:X}')

    for ini, fim, nome, obj in objs:
        # as seções de código, cada uma no seu lugar (com -ffunction-sections, uma por função; as cópias
        # COMDAT descartadas por tools/elf_comdat.py já não estão alocadas)
        comuns = [x['nome'] for x in obj.simbolos if x['secao'] == 0xFFF2]  # SHN_COMMON
        if comuns:
            sys.exit(f'{nome}: {", ".join(comuns)} é símbolo COMMON (global de C sem inicializador), que ainda '
                     'não é suportado no build: não está em seção nenhuma, então nem o código nem uma âncora o põem '
                     'no lugar')
        if ini is None:  # arquivo só de dados (T-63)
            if obj.codigo():
                sys.exit(f'{nome}: o objeto tem código, mas o progress/decompiled.csv não dá nenhuma função dele')
            ini = fim = 0
        codigo = {s['i']: ini + off for s, off in obj.codigo()}
        tam = max((va - ini + obj.secoes[i]['tam'] for i, va in codigo.items()), default=0)
        if tam != fim - ini:
            sys.exit(f'{nome}: o código compilado tem {tam} B, e o progress/decompiled.csv dá {fim - ini} B '
                     f'(0x{ini:08X}-0x{fim:08X})')
        rels = [r for i, va in codigo.items() for r in relocacoes(obj, obj.secoes[i], va, elf)]
        de_fora_de(rels, nome)
        for x in obj.simbolos:
            if x['tipo'] == 2 and x['secao'] in codigo and x['nome']:
                va = codigo[x['secao']] + x['valor']
                if x['bind'] != 0 and SIMBOLO_OK.match(x['nome']):
                    nomes_func[va] = x['nome']
                else:
                    locais.setdefault(nome, {})[va] = x['nome']
        # onde cada seção de dados do objeto começa, pelas relocações do código
        comeco = {}
        for simb, adendo, final, off in rels:
            si = simb['secao']
            if si == 0 or si >= len(obj.secoes):
                continue
            sec_nome = obj.secoes[si]['nome']
            if sec_nome in ('.rodata', '.data', '.bss'):
                comeco.setdefault(sec_nome, set()).add((final - simb['valor'] - adendo) & 0xFFFFFFFF)
        for secao, tam in obj.alocadas():
            if elf_obj.eh_codigo(secao):
                continue
            if secao in ('.ctors', '.dtors'):
                tabela = set(elf.tabela(secao))
                s = obj.secao(secao)
                for simb, adendo, _final, off in [(obj.simbolos[k], int.from_bytes(s['dados'][o:o + 4], 'little'),
                                                    None, o) for o, _t, k in obj.relocs.get(s['i'], [])]:
                    alvo = codigo[simb['secao']] + simb['valor'] + adendo if simb['secao'] in codigo else None
                    if alvo not in tabela:
                        sys.exit(f'{nome}: a entrada {secao}+0x{off:X} não aponta para uma função do arquivo '
                                 f'que esteja no {secao} original')
                continue
            if secao not in ('.rodata', '.data', '.bss'):
                motivo = (' (constantes float: o psp_cc.sh precisa do --inicio para apontá-las ao original)'
                          if secao.startswith('.rodata.cst') else '')
                sys.exit(f'{nome}: a seção {secao} ({tam} B) ainda não é suportada no build{motivo}')
            cands = comeco.get(secao, set())
            # âncora: uma linha do decompiled.csv dentro da seção de mesmo nome do original
            ancs = [(va, n) for va, n in ancoras.get(nome, ('', []))[1]
                    if secao in elf.secoes and elf.secoes[secao][0] <= va < elf.secoes[secao][1]]
            if len(ancs) > 1:
                sys.exit(f'{nome}: mais de uma linha do progress/decompiled.csv no {secao}')
            if ancs:
                va, n = ancs[0]
                if n != tam:
                    sys.exit(f'{nome}: a linha 0x{va:08X} do progress/decompiled.csv dá {n} B, e o {secao} do '
                             f'objeto tem {tam} B')
                if cands and cands != {va}:
                    sys.exit(f'{nome}: o código põe o {secao} em 0x{min(cands):08X}, e a linha do '
                             f'progress/decompiled.csv em 0x{va:08X}')
                cands = {va}
            if not cands:
                sys.exit(f'{nome}: o objeto tem {secao} ({tam} B), mas o código dele não usa esses dados: dê o '
                         f'endereço deles no original com uma linha no progress/decompiled.csv '
                         f'(endereço,{tam},arquivo)')
            if len(cands) > 1:
                sys.exit(f'{nome}: o código põe o {secao} em lugares diferentes do original: '
                         + ', '.join(f'0x{c:08X}' for c in sorted(cands)))
            r0 = cands.pop()
            if secao != '.bss':
                dados_obj, masc = obj.mascara(secao)
                orig = elf.d[r0 - elf.delta:r0 - elf.delta + tam]
                if len(orig) != tam or not all(m == 0 or a == b for a, b, m in zip(orig, dados_obj, masc)):
                    sys.exit(f'{nome}: o {secao} do objeto ({tam} B) não é o que o original tem em 0x{r0:08X}')
            dados.append((secao, r0, r0 + tam, nome))
            si_sec = obj.secao(secao)['i']
            for x in obj.simbolos:
                if x['secao'] == si_sec and x['tipo'] in (0, 1) and x['nome'] and not x['nome'].startswith('$'):
                    dados_def.setdefault(nome, {})[r0 + x['valor']] = x['nome']
            # relocações dentro dos dados (um ponteiro para função, para string de outro arquivo)
            de_fora_de(relocacoes(obj, obj.secao(secao), r0, elf) if secao != '.bss' else [], nome)
    # um dado que um arquivo define e outro usa pelo nome: o original tem de concordar com o lugar dele
    definido_em = {n: va for ds in dados_def.values() for va, n in ds.items()}
    for sim, va, onde in usos:
        if sim in definido_em and definido_em[sim] != va:
            sys.exit(f'{sim}: {onde} usa 0x{va:08X} no original, mas o arquivo que o define o põe em '
                     f'0x{definido_em[sim]:08X}')
    for n, (_t, ancs) in ancoras.items():
        for va, _b in ancs:
            if not any(d[3] == n and d[1] == va for d in dados):
                sys.exit(f'{n}: a linha 0x{va:08X} do progress/decompiled.csv não corresponde a nenhuma seção '
                         'de dados do objeto')
    dados.sort(key=lambda x: (x[0], x[1]))
    for (s1, a1, b1, n1), (s2, a2, _b2, n2) in zip(dados, dados[1:]):
        if s1 == s2 and a2 < b1:
            sys.exit(f'os dados {s1} de {n1} e de {n2} se sobrepõem')
    return dados, de_fora, nomes_func, locais, dados_def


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


def gerar_simbolos(elf_caminho, de_fora=None, nomes_func=None):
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
    # tamanho exato das funções decompiladas (o C/C++ já provou onde cada uma termina); uma que o Ghidra
    # não separou (uma cópia COMDAT colada na função anterior, por exemplo) entra na lista
    exatos = {int(r['vaddr'], 16): int(r['bytes'])
              for r in ler_csv(os.path.join(RAIZ, 'progress', 'decompiled.csv'))
              if lo_t <= int(r['vaddr'], 16) < hi_t}  # fora do .text, a linha ancora dados
    ja = {va for va, _n in funcs}
    funcs = sorted(funcs + [(va, f'FUN_{va:08x}') for va in exatos if va not in ja])
    L = ['// Gerado por tools/splat_config.py --aplicar a partir de symbols/. Não editar à mão.',
         '// Funções: início e tamanho até a próxima (lista do Ghidra), ou o tamanho exato das que já',
         '// estão em C/C++ (progress/decompiled.csv); nome só quando verificado.']
    usados = set()
    inicios = [va for va, _n in funcs]
    for k, (va, nome_g) in enumerate(funcs):
        prox = inicios[k + 1] if k + 1 < len(inicios) else None
        nome = nomes.get(va, (nome_g, 'func'))[0]
        if va in (nomes_func or {}):  # função definida por um arquivo C/C++ do build: o nome dele
            nome = nomes_func[va]
        elif PROVISORIO.match(nome) and va in reais:  # nome real que um arquivo C/C++ usa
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
    dados, de_fora, nomes_func, locais, dados_def = analisar_unidades(unidades, a.elf, ancoras_de_dados())
    yaml = gerar_yaml(spec, dados)
    simbolos, nf, nt = gerar_simbolos(a.elf, de_fora, nomes_func)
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
            f.write('/* Dados que os arquivos C/C++ definem, pelo nome que o asm usa (o do splat ou o rótulo). */\n')
            rotulos = {int(r['vaddr'], 16): r['nome'] for r in ler_csv(os.path.join(RAIZ, 'symbols', 'eboot.csv'))
                       if r['tipo'] == 'dado'}
            ja = set(de_fora)
            for _u, ds in sorted(dados_def.items()):
                for va in sorted(ds):
                    for n in (f'D_{va:08X}', rotulos.get(va)):
                        if n and n not in ja and n != ds[va] and SIMBOLO_OK.match(n):
                            ja.add(n)
                            f.write(f'{n} = 0x{va:08X};\n')
            f.write('/* Funções locais (static, _GLOBAL__I_) dos arquivos C/C++, que o asm chama pelo nome do splat. */\n')
            for _u, fs in sorted(locais.items()):
                for va in sorted(fs):
                    f.write(f'func_{va:08X} = 0x{va:08X};\n')
        # objdiff: o asm de referência chama essas funções pelo nome do splat
        with open(os.path.join(DECOMP, 'build', 'objdiff_mapeamentos.json'), 'w', encoding='utf-8',
                  newline='\n') as f:
            json.dump({u: {f'func_{va:08X}': n for va, n in fs.items()} for u, fs in locais.items()}, f, indent=1)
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
