#!/usr/bin/env python3
"""Mapa das unidades de compilação do `.text` do EBOOT (T-03, Fase 1.5 do ACTION_PLAN).

Só leitura, só biblioteca padrão. Lê `base/EBOOT.elf`, `symbols/ghidra_functions.csv`,
`symbols/eboot.csv` e os CSVs de casamento de bibliotecas em `experiments/compiler/results/`.

    py -3 -X utf8 tools/unit_map.py             # mostra o resumo; não grava nada
    py -3 -X utf8 tools/unit_map.py --validar   # testa o método nas fronteiras de objeto conhecidas
    py -3 -X utf8 tools/unit_map.py --cortes 0x08960C48 0x08983688   # cada corte de uma faixa
    py -3 -X utf8 tools/unit_map.py --aplicar   # grava symbols/units.csv e a seção gerada do EBOOT_MAP.md

O que o GCC 3.3 da Sony faz e a ferramenta usa (medido no compilador; EBOOT_MAP.md e FINDINGS):
  - `_GLOBAL__I_<x>` (no `.ctors`) é a última função de um arquivo C++ com objeto global; se o
    arquivo também tem destrutor global, `_GLOBAL__D_<x>` (no `.dtors`) vem logo depois e fecha o
    arquivo.
  - strings e tabelas de `switch` vão para o `.rodata` do próprio arquivo, sem mescla entre
    arquivos; constantes `float` vão para `.rodata.cst4`, que o linker mescla: cada constante fica no
    primeiro arquivo (na ordem de link) que a usa.
  - o `.rodata` sai na mesma ordem de arquivos que o `.text`; um arquivo ocupa um trecho contínuo.

Um "corte" é a fronteira entre duas funções vizinhas. Cada corte recebe uma classe:
  exato     é fim de arquivo: `.ctors`/`.dtors`, troca de objeto entre duas funções de biblioteca
            casadas vizinhas, ou o único corte possível entre dois arquivos conhecidos diferentes
  cola      não é fim de arquivo: as funções dos dois lados usam a mesma string, ou ficam entre duas
            funções do mesmo arquivo conhecido (caminho de fonte ou objeto casado)
  ordem     não é fim de arquivo: o `.rodata` dos dois lados se cruza (o dono de uma string, tabela de
            `switch` ou `float` é a primeira função que o usa)
  possivel  nenhuma regra decide
Um "bloco" vai de um corte exato ao próximo: contém arquivos inteiros. Um "átomo" vai de um corte
exato ou possível ao próximo: está inteiro dentro de um arquivo.
"""
import argparse
import bisect
import csv
import os
import re
import struct
import sys
from collections import Counter, defaultdict

ELF_SIZE = 5862704
RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
NUL = b'\x00'
PREFIXO_FONTE = '/resource/WebService/rom/release/Tow/tow3/tow3a/trunk/'
MAPA_MD = os.path.join(RAIZ, 'EBOOT_MAP.md')
UNITS_CSV = os.path.join(RAIZ, 'symbols', 'units.csv')
INICIO_MD, FIM_MD = '<!-- UNIT_MAP:START -->', '<!-- UNIT_MAP:END -->'

# opcodes MIPS que leem/gravam memória com base + deslocamento (inclui FPU e VFPU do Allegrex)
MEM = {0x20, 0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x28, 0x29, 0x2A, 0x2B, 0x2E,
       0x31, 0x39, 0x32, 0x3A, 0x35, 0x3D, 0x36, 0x3E}
VFPU_MEM = {0x32, 0x3A, 0x35, 0x3D, 0x36, 0x3E}  # os 2 bits de baixo do deslocamento têm outro uso
ESCREVE_RT = {0x08, 0x09, 0x0A, 0x0B, 0x0C, 0x0D, 0x0E, 0x20, 0x21, 0x22, 0x23, 0x24, 0x25, 0x26}


# --------------------------------------------------------------------------- leitura

class Elf:
    def __init__(self, caminho):
        d = open(caminho, 'rb').read()[:ELF_SIZE]
        self.d = d
        shoff, = struct.unpack_from('<I', d, 0x20)
        shentsize, shnum, shstrndx = struct.unpack_from('<HHH', d, 0x2E)
        brutas = [struct.unpack_from('<IIIIIIIIII', d, shoff + i * shentsize) for i in range(shnum)]
        tab = brutas[shstrndx][4]
        self.secoes = {}
        for s in brutas:
            nome = d[tab + s[0]:d.index(NUL, tab + s[0])].decode()
            if s[3]:
                self.secoes[nome] = (s[3], s[3] + s[5])
        phoff, = struct.unpack_from('<I', d, 0x1C)
        _t, p_off, p_vaddr = struct.unpack_from('<III', d, phoff)
        self.delta = p_vaddr - p_off

    def u32(self, va):
        return struct.unpack_from('<I', self.d, va - self.delta)[0]

    def palavras(self, va, n):
        return struct.unpack_from(f'<{n}I', self.d, va - self.delta)

    def tabela(self, secao):
        lo, hi = self.secoes[secao]
        return [c for c in self.palavras(lo, (hi - lo) // 4) if c not in (0, 0xFFFFFFFF)]

    def string(self, va, maximo=512):
        """Texto C em `va` (ASCII, EUC-JP ou Shift-JIS sem katakana de meia largura), ou None."""
        o = va - self.delta
        fim = self.d.find(NUL, o, o + maximo)
        if fim < o + 2:
            return None
        s = self.d[o:fim]
        if not all(b >= 0x20 or b in (9, 10, 13) for b in s):
            return None
        if all(b < 0x7F for b in s):
            return s.decode('ascii')
        for cod in ('euc_jp', 'cp932'):
            try:
                t = s.decode(cod)
            except UnicodeDecodeError:
                continue
            if not any('｡' <= ch <= 'ﾟ' for ch in t):  # meia largura: quase sempre lixo
                return t
        return None


def ler_csv(caminho):
    with open(caminho, encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def ler_funcoes():
    fs = [(int(r['vaddr'], 16), int(r['tamanho_corpo']), int(r['ate_proxima']))
          for r in ler_csv(os.path.join(RAIZ, 'symbols', 'ghidra_functions.csv'))]
    return sorted(fs)


def ler_nomes():
    nomes = {}
    for r in ler_csv(os.path.join(RAIZ, 'symbols', 'eboot.csv')):
        if r['tipo'] == 'func':
            nomes[int(r['vaddr'], 16)] = (r['nome'], r['fonte'])
    manuais = os.path.join(RAIZ, 'symbols', 'manual_names.csv')
    if os.path.exists(manuais):
        for r in ler_csv(manuais):
            nomes[int(r['vaddr'], 16)] = (r['nome'], 'manual')
    return nomes


def ler_objetos(nomes):
    """vaddr -> (biblioteca, objeto) das funções de biblioteca casadas (o nome no eboot.csv confere:
    é ele que decide o 1:1 e descarta casamento ambíguo, como o de função vazia).

    Objeto da LibTomCrypt sai como caminho (`src/ciphers/twofish/twofish.c`), igual ao do `assert`.
    """
    pasta = os.path.join(RAIZ, 'experiments', 'compiler', 'results')
    fontes = [(f'libs_1.7.1_{b}.csv', b) for b in ('libc', 'libm', 'libgcc', 'libstdc++', 'libsupc++')]
    fontes.append(('ltc_sony-1.7.1_O3.csv', 'libtomcrypt'))
    obj = {}
    for arq, lib in fontes:
        caminho = os.path.join(pasta, arq)
        if not os.path.exists(caminho):
            continue
        for r in ler_csv(caminho):
            if r['resultado'] != 'IGUAL' or not r['vaddr']:
                continue
            va = int(r['vaddr'], 16)
            if nomes.get(va, ('',))[0] != r['funcao']:
                continue
            o = r['objeto']
            if lib == 'libtomcrypt':
                o = ltc_caminho(o)
            obj[va] = (lib, o)
    return obj


def ltc_caminho(objeto):
    """`src_pk_asn1_der_bit_der_length_bit_string.c.o` -> chave comparável a um caminho de fonte."""
    return objeto[:-2] if objeto.endswith('.o') else objeto


def chave(caminho):
    """Chave para comparar caminho de fonte e nome de objeto da LibTomCrypt (`/` vira `_`)."""
    return caminho.replace('/', '_')


# --------------------------------------------------------------------------- referências

def desvio(w, pc):
    """(destino, incondicional) se `w` é desvio ou salto com delay slot (sem `jal`/`jalr`), ou None."""
    op, rs, rt = w >> 26, (w >> 21) & 31, (w >> 16) & 31
    imm = w & 0xFFFF
    rel = (pc + 4 + ((imm - 0x10000 if imm & 0x8000 else imm) << 2)) & 0xFFFFFFFF
    if op in (0x04, 0x05, 0x06, 0x07, 0x14, 0x15, 0x16, 0x17):
        return rel, op == 0x04 and rs == 0 and rt == 0  # `b` é `beq zero, zero`
    if op == 0x01 and rt in (0x00, 0x01, 0x02, 0x03):
        return rel, False
    if op in (0x11, 0x12) and rs == 0x08:  # bc1f/bc1t (FPU), bvf/bvt (VFPU)
        return rel, False
    if op == 0x02:  # j
        return ((pc + 4) & 0xF0000000) | ((w & 0x03FFFFFF) << 2), True
    if op == 0 and w & 63 == 0x08:  # jr
        return None, True
    return None


def referencias(elf, va, tam):
    """Endereços absolutos que a função monta com `lui` + `addiu`/`ori`/load/store: [(alvo, opcode)].

    O valor de cada `lui` segue o fluxo para a frente: um desvio leva o estado (depois da delay slot)
    até o destino. É o caso do `assert` do GCC: `lui` na delay slot, `addiu` no caminho de falha,
    depois do `jr ra`. `addu` com um registrador que tem `lui` mantém a base (acesso indexado).
    """
    out = []
    hi = {}
    pendente = {}  # pc -> estado que chega por desvio
    vivo, salto = True, None
    for k, w in enumerate(elf.palavras(va, tam // 4)):
        pc = va + 4 * k
        if pc in pendente:
            h2 = pendente.pop(pc)
            hi = {r: v for r, v in hi.items() if h2.get(r) == v} if vivo else dict(h2)
        elif not vivo:
            hi = {}
        vivo = True
        op, rs, rt = w >> 26, (w >> 21) & 31, (w >> 16) & 31
        imm = w & 0xFFFF
        simm = imm - 0x10000 if imm & 0x8000 else imm
        if op == 0x0F:  # lui
            hi[rt] = imm << 16
        else:
            if rs in hi and (op in (0x09, 0x0D) or op in MEM):
                if op == 0x0D:
                    out.append((hi[rs] | imm, op))
                else:
                    out.append(((hi[rs] + (simm & ~3 if op in VFPU_MEM else simm)) & 0xFFFFFFFF, op))
            if op == 0:
                rd, fn = (w >> 11) & 31, w & 63
                if fn == 0x21 and rd and (rs in hi or rt in hi):
                    hi[rd] = hi[rs] if rs in hi else hi[rt]
                else:
                    hi.pop(rd, None)
            elif op in ESCREVE_RT:
                hi.pop(rt, None)
            elif op == 0x03:  # jal escreve ra
                hi.pop(31, None)
        if salto is not None:  # esta instrução era a delay slot
            destino, incondicional = salto
            if destino is not None and pc < destino < va + tam:  # só para a frente
                if destino in pendente:
                    pendente[destino] = {r: v for r, v in hi.items() if pendente[destino].get(r) == v}
                else:
                    pendente[destino] = dict(hi)
            vivo = not incondicional
            salto = None
        else:
            salto = desvio(w, pc)
    return out


# --------------------------------------------------------------------------- análise

class Mapa:
    def __init__(self, elf, objetos_exatos=True, secoes_ordem=('.rodata',)):
        self.elf = elf
        self.objetos_exatos = objetos_exatos
        self.secoes_ordem = secoes_ordem
        self.ro = elf.secoes['.rodata']
        self.texto = elf.secoes['.text']
        self.ctors, self.dtors = elf.tabela('.ctors'), elf.tabela('.dtors')
        self._funcoes()
        self.fde = self._fdes()
        self.nomes = ler_nomes()
        self.objetos = ler_objetos(self.nomes)
        self.refs = [referencias(elf, va, ate) for va, _c, ate in self.funcs]
        self._ancoras()
        self._fontes()
        self._rotulos()
        self._fins_exatos()
        self.inferidos = {}  # k -> par de arquivos que o corte separa
        while True:  # um corte exato inferido muda os blocos: repete até parar
            self._cortes()
            novos = self._inferir()
            if not novos:
                break
            self.inferidos.update(novos)

    # ---- funções e índices

    def _funcoes(self):
        lo_t, hi_t = self.texto
        funcs = [f for f in ler_funcoes() if lo_t <= f[0] < hi_t]
        # o Ghidra não cria função para um `_GLOBAL__I_`/`_D_` que só o .ctors/.dtors referencia
        inicios = {f[0] for f in funcs}
        self.ctor_sem_funcao = sorted(c for c in set(self.ctors) | set(self.dtors) if c not in inicios)
        funcs = sorted(funcs + [(c, 0, 0) for c in self.ctor_sem_funcao])
        self.funcs = []
        for i, (va, corpo, ate) in enumerate(funcs):
            prox = funcs[i + 1][0] if i + 1 < len(funcs) else hi_t
            self.funcs.append((va, corpo, prox - va if corpo == 0 else min(ate, prox - va)))
        self.inicios = [f[0] for f in self.funcs]

    def _fdes(self):
        """Índices das funções cobertas por uma FDE do .eh_frame (compiladas com exceções).

        Só vale num sentido: função com FDE não é código do jogo (o jogo não tem exceções, P-102).
        Função sem FDE pode estar num arquivo com exceções (o GCC 3.3 não emite FDE para função que
        não pode lançar), então a troca com/sem FDE não marca fim de arquivo.
        """
        lo, hi = self.elf.secoes['.eh_frame']
        faixas, o = [], lo
        while o + 8 <= hi:
            ln, cid = struct.unpack_from('<II', self.elf.d, o - self.elf.delta)
            if ln == 0:
                break
            if cid != 0:
                ini, tam = struct.unpack_from('<II', self.elf.d, o - self.elf.delta + 8)
                faixas.append((ini, ini + tam))
            o += 4 + ln
        faixas.sort()
        inis = [f[0] for f in faixas]
        out = set()
        for i, (va, _c, _a) in enumerate(self.funcs):
            j = bisect.bisect_right(inis, va) - 1
            if j >= 0 and faixas[j][0] <= va < faixas[j][1]:
                out.add(i)
        return out

    def indice(self, va):
        """Índice da função que contém `va` (a última que começa em ou antes de `va`)."""
        return bisect.bisect_right(self.inicios, va) - 1

    def va(self, k):
        """Endereço do corte k (início da função k; o fim do .text para k = n)."""
        return self.funcs[k][0] if k < len(self.funcs) else self.texto[1]

    # ---- evidências

    def _ancoras(self):
        lo, hi = self.ro
        usuarios, ops = defaultdict(set), defaultdict(set)
        for i, rs in enumerate(self.refs):
            for alvo, op in rs:
                if lo <= alvo < hi:
                    usuarios[alvo].add(i)
                    ops[alvo].add(op)
        self.usuarios = usuarios
        # tabela de switch: `lui`+`addiu` monta o endereço; as entradas apontam para a própria função
        self.tabelas = {a: min(u) for a, u in usuarios.items()
                        if 0x09 in ops[a] and len(u) == 1 and self._e_tabela_switch(a, min(u))}
        self.strings = {a: u for a, u in usuarios.items()
                        if 0x09 in ops[a] and a % 4 == 0 and a not in self.tabelas and self.elf.string(a)}
        self.floats = {a: u for a, u in usuarios.items()
                       if 0x31 in ops[a] and a not in self.strings and a not in self.tabelas}
        # âncoras privadas (um arquivo só pode usá-las): dono = primeira função que usa
        self.privadas = {a: ('string', min(u)) for a, u in self.strings.items()}
        self.privadas.update({a: ('switch', i) for a, i in self.tabelas.items()})

    def _e_tabela_switch(self, alvo, i):
        lo, hi = self.funcs[i][0], self.funcs[i][0] + self.funcs[i][2]
        n = 0
        while n < 512 and lo <= self.elf.u32(alvo + 4 * n) < hi:
            n += 1
        return n >= 2

    def _fontes(self):
        """Caminhos de arquivo-fonte no .rodata: {endereço: (caminho curto, [usuários])}."""
        lo, hi = self.ro
        padrao = re.compile(rb'(?:/resource/[\w./-]+|src/[\w./-]+)\.(?:cpp|c)\x00')
        self.fontes = {}
        for mt in padrao.finditer(self.elf.d, lo - self.elf.delta, hi - self.elf.delta):
            a = mt.start() + self.elf.delta
            s = mt.group()[:-1].decode()
            curto = s[len(PREFIXO_FONTE):] if s.startswith(PREFIXO_FONTE) else s
            self.fontes[a] = (curto, sorted(self.usuarios.get(a, ())))

    def _rotulos(self):
        """Arquivo conhecido de cada função: caminho de fonte que ela usa ou objeto casado."""
        rot, conflito = {}, set()
        self.exibir = {}  # chave -> nome para mostrar
        for _a, (curto, us) in self.fontes.items():
            c = chave(curto)
            self.exibir[c] = curto
            for i in us:
                if rot.get(i, c) != c:
                    conflito.add(i)
                rot[i] = c
        for i, (va, _c, _a) in enumerate(self.funcs):
            o = self.objetos.get(va)
            if o is None:
                continue
            c = chave(o[1]) if o[0] == 'libtomcrypt' else f'{o[0]}:{o[1]}'
            self.exibir.setdefault(c, o[1] if o[0] == 'libtomcrypt' else f'{o[0]} {o[1]}')
            if rot.get(i, c) != c:
                conflito.add(i)
            rot[i] = c
        for i in conflito:
            rot.pop(i, None)
        self.rotulo, self.rotulo_conflito = rot, sorted(conflito)

    def _fins_exatos(self):
        """Fins exatos dados pelo binário: {índice da última função do arquivo: motivo}."""
        self.fins = {}
        dtors = set(self.dtors)
        for c in self.ctors:
            ultima = c + 0x20 if c + 0x20 in dtors else c
            self.fins[self.indice(ultima)] = '_GLOBAL__D_' if ultima != c else '_GLOBAL__I_'
        self.trocas_objeto = []  # cortes entre duas funções casadas vizinhas de objetos diferentes
        for i in range(len(self.funcs) - 1):
            o1, o2 = self.objetos.get(self.funcs[i][0]), self.objetos.get(self.funcs[i + 1][0])
            if o1 and o2 and o1 != o2:
                self.trocas_objeto.append(i + 1)
                if self.objetos_exatos:
                    self.fins.setdefault(i, 'objeto')

    # ---- classificação dos cortes

    def _cortes(self):
        n = len(self.funcs)
        fins = dict(self.fins)
        for k in self.inferidos:
            fins.setdefault(k - 1, 'rotulo')
        self.fins_todos = fins
        self.exatos = sorted({0, n} | {e + 1 for e in fins})
        bloco_de = [0] * n
        for b in range(len(self.exatos) - 1):
            for i in range(self.exatos[b], self.exatos[b + 1]):
                bloco_de[i] = b
        self.bloco_de = bloco_de

        # cola: a mesma string; ou duas funções do mesmo arquivo conhecido e tudo entre elas
        dif = [0] * (n + 2)
        self.strings_entre_arquivos = []
        for a, u in self.strings.items():
            if len(u) < 2:
                continue
            if bloco_de[min(u)] != bloco_de[max(u)]:  # seria um `const char[]` global: não cola
                self.strings_entre_arquivos.append(a)
                continue
            dif[min(u) + 1] += 1
            dif[max(u) + 1] -= 1
        rotulados = sorted(self.rotulo)
        self.pares_diferentes = []  # (i, j): funções vizinhas rotuladas de arquivos diferentes
        self.rotulo_cruza_exato = []
        for i, j in zip(rotulados, rotulados[1:]):
            if self.rotulo[i] == self.rotulo[j]:
                if bloco_de[i] != bloco_de[j]:
                    self.rotulo_cruza_exato.append((i, j))
                    continue
                dif[i + 1] += 1
                dif[j + 1] -= 1
            else:
                self.pares_diferentes.append((i, j))
        colado, acc = [False] * (n + 1), 0
        for k in range(n + 1):
            acc += dif[k]
            colado[k] = acc > 0

        # .rodata: divisão em cada corte exato; âncora só vale se cai no .rodata do bloco do dono
        # (as que caem fora são dados `const` de outro arquivo); nova divisão só com as que ficaram
        self.divisao, self.ancoras, self.fora = {}, {}, Counter()
        for secao in self.secoes_ordem:
            if secao == '.rodata':
                base = dict(self.privadas)
                extras = {a: ('float', min(u)) for a, u in self.floats.items() if a not in base}
            else:  # .data/.bss: só para --validar (não servem: globais `extern`)
                lo, hi = self.elf.secoes[secao]
                base, extras = {}, {}
                for i, rs in enumerate(self.refs):
                    for alvo, _op in rs:
                        if lo <= alvo < hi and (alvo not in base or i < base[alvo][1]):
                            base[alvo] = ('global', i)
            div = self._divisao(secao, base)
            ficam = {}
            for a, (t, i) in list(base.items()) + list(extras.items()):
                b = bloco_de[i]
                if div[self.exatos[b]][0] <= a < div[self.exatos[b + 1]][1]:
                    ficam[a] = (t, i)
                else:
                    self.fora[(secao, t)] += 1
            self.ancoras[secao] = ficam
            self.divisao[secao] = self._divisao(secao, ficam)

        # ordem, dentro de cada bloco: o maior endereço de âncora com dono < k contra o menor com
        # dono >= k
        self.recusa = defaultdict(set)
        for secao, anc in self.ancoras.items():
            por_dono = defaultdict(list)
            for a, (_t, i) in anc.items():
                por_dono[i].append(a)
            for b in range(len(self.exatos) - 1):
                ini, fim = self.exatos[b], self.exatos[b + 1]
                pmax, m = {}, -1
                for k in range(ini, fim):
                    m = max([m] + por_dono.get(k, []))
                    pmax[k + 1] = m
                m = 1 << 32
                for k in range(fim - 1, ini, -1):
                    m = min([m] + por_dono.get(k, []))
                    if pmax[k] > m:
                        self.recusa[k].add(secao)
        exatos = set(self.exatos)
        self.cortes = ['exato' if k in exatos else 'cola' if colado[k] else
                       'ordem' if self.recusa.get(k) else 'possivel' for k in range(n + 1)]

    def _divisao(self, secao, ancoras):
        """Para cada corte exato k: (limite_baixo, limite_alto, âncoras do lado errado).

        A fronteira dos dados fica em [limite_baixo, limite_alto]: o ponto que deixa menos âncoras
        do lado errado.
        """
        lo_s, hi_s = self.elf.secoes[secao]
        anc = sorted((a, i) for a, (_t, i) in ancoras.items())
        out = {}
        for k in self.exatos:
            v = sum(1 for _a, i in anc if i < k)
            melhor, ps = v, [0]
            for p, (_a, i) in enumerate(anc, 1):
                v += -1 if i < k else 1
                if v < melhor:
                    melhor, ps = v, [p]
                elif v == melhor:
                    ps.append(p)
            baixo = anc[ps[0] - 1][0] + 1 if ps[0] > 0 else lo_s
            alto = anc[ps[-1]][0] if ps[-1] < len(anc) else hi_s
            out[k] = (baixo, alto, melhor)
        return out

    def _inferir(self):
        """Entre duas funções de arquivos diferentes há fim de arquivo; se só um corte é possível, é ele."""
        novos = {}
        for i, j in self.pares_diferentes:
            ks = [k for k in range(i + 1, j + 1) if self.cortes[k] in ('exato', 'possivel')]
            if len(ks) == 1 and self.cortes[ks[0]] == 'possivel':
                novos[ks[0]] = (self.rotulo[i], self.rotulo[j])
        return novos

    # ---- visão por bloco e por região

    def regiao_da_funcao(self, i):
        va = self.funcs[i][0]
        o = self.objetos.get(va)
        if o:
            return o[0]
        c = self.rotulo.get(i)
        if c is not None:
            return 'game' if self.exibir[c].startswith('src/sys') or self.exibir[c].startswith('src/tow') \
                else 'libtomcrypt'
        fonte = self.nomes.get(va, ('', ''))[1]
        if fonte in ('exp_alfa',) or self.fins_todos.get(i) in ('_GLOBAL__I_', '_GLOBAL__D_') and \
                va < self.primeira_ltc():
            return 'game'
        return None

    def primeira_ltc(self):
        if not hasattr(self, '_ltc'):
            self._ltc = min((self.funcs[i][0] for i, c in self.rotulo.items()
                             if not self.exibir[c].startswith(('src/sys', 'src/tow'))
                             and self.exibir[c].startswith('src/')), default=self.texto[1])
        return self._ltc

    def blocos(self):
        """Uma linha por bloco (de corte exato a corte exato)."""
        out = []
        anc = self.ancoras['.rodata']
        ro_por_dono = defaultdict(list)
        for a, (_t, i) in anc.items():
            ro_por_dono[i].append(a)
        for b in range(len(self.exatos) - 1):
            ini, fim = self.exatos[b], self.exatos[b + 1]
            regs = Counter(r for r in (self.regiao_da_funcao(i) for i in range(ini, fim)) if r)
            arquivos = []
            for i in range(ini, fim):
                c = self.rotulo.get(i)
                if c is not None and self.exibir[c] not in arquivos:
                    arquivos.append(self.exibir[c])
            ro = [a for i in range(ini, fim) for a in ro_por_dono.get(i, [])]
            possiveis = sum(1 for k in range(ini + 1, fim) if self.cortes[k] == 'possivel')
            out.append({
                'inicio': self.va(ini), 'fim': self.va(fim), 'funcoes': fim - ini,
                'regiao': '+'.join(r for r, _n in regs.most_common()) or 'unknown',
                'fim_por': self.fins_todos.get(fim - 1, 'fim do .text' if fim == len(self.funcs) else '?'),
                'arquivos': arquivos, 'rodata': (min(ro), max(ro)) if ro else None,
                'atomos': possiveis + 1, 'possiveis': possiveis,
            })
        return out


# --------------------------------------------------------------------------- saída

def hx(v):
    return f'0x{v:08X}'


def gravar_csv(m, blocos):
    with open(UNITS_CSV, 'w', encoding='utf-8', newline='\n') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['inicio', 'fim', 'bytes', 'funcoes', 'regiao', 'fim_por', 'atomos',
                    'rodata_min', 'rodata_max', 'arquivos'])
        for b in blocos:
            w.writerow([hx(b['inicio']), hx(b['fim']), b['fim'] - b['inicio'], b['funcoes'], b['regiao'],
                        b['fim_por'], b['atomos'], hx(b['rodata'][0]) if b['rodata'] else '',
                        hx(b['rodata'][1]) if b['rodata'] else '', ';'.join(b['arquivos'])])


def validar(elf):
    """Esconde as trocas de objeto conhecidas das bibliotecas e conta quantas cada conjunto de regras
    recusa (chama de cola ou ordem). Cada recusa é um erro do método."""
    out = []
    for secoes in (('.rodata',), ('.rodata', '.data'), ('.rodata', '.bss')):
        v = Mapa(elf, objetos_exatos=False, secoes_ordem=secoes)
        recusadas = [k for k in v.trocas_objeto if v.cortes[k] in ('cola', 'ordem')]
        out.append((secoes, len(v.trocas_objeto), recusadas, v))
    return out


def secao_md(m, blocos, validacao):
    """Seção gerada do EBOOT_MAP.md (em inglês: é documento de coordenação, D6)."""
    MOTIVO = {'_GLOBAL__I_': 'static ctor', '_GLOBAL__D_': 'static dtor', 'objeto': 'object change',
              'rotulo': 'inferred', 'fim do .text': 'end of .text', '?': '?'}
    c = Counter(m.cortes[1:-1])
    L = [INICIO_MD, '<!-- Generated by tools/unit_map.py --aplicar. Do not edit by hand. -->', '']
    L += ['### Numbers', '',
          '| Measure | Value |', '|---|---:|',
          f'| Functions in `.text` (Ghidra list + {len(m.ctor_sem_funcao)} static ctor/dtor it missed) | {len(m.funcs):,} |',
          f'| Private `.rodata` anchors: strings / switch tables / `float` constants | '
          f'{len(m.strings):,} / {len(m.tabelas):,} / {len(m.floats):,} |',
          f'| Anchors dropped (outside their owner\'s block: `const` data of another file) | '
          f'{sum(m.fora.values())} |',
          f'| Cuts between neighbouring functions | {sum(c.values()):,} |',
          f'| &nbsp;&nbsp;exact (file boundary) | {c["exato"]:,} |',
          f'| &nbsp;&nbsp;glued (same file: shared string or between two functions of one known file) | {c["cola"]:,} |',
          f'| &nbsp;&nbsp;order (not a boundary: the `.rodata` of both sides interleaves) | {c["ordem"]:,} |',
          f'| &nbsp;&nbsp;possible (no rule decides yet) | {c["possivel"]:,} |',
          f'| Blocks (exact cut to exact cut: whole files only) | {len(blocos):,} |',
          f'| Atoms (no possible cut inside: part of one file) | {sum(b["atomos"] for b in blocos):,} |',
          '']
    L += ['### Check', '',
          'Known file boundaries in the libraries (two neighbouring matched functions from different '
          'objects), hidden from the rules. A rule set that calls one of them glued or order is wrong.', '',
          '| Rules | Known boundaries | Refused |', '|---|---:|---:|']
    nomes = {('.rodata',): 'string, same-file and `.rodata` order (used)',
             ('.rodata', '.data'): 'the same plus `.data` order (rejected)',
             ('.rodata', '.bss'): 'the same plus `.bss` order (rejected)'}
    for secoes, total, recusadas, _v in validacao:
        L.append(f'| {nomes[secoes]} | {total} | {len(recusadas)} |')
    L.append('')
    # regiões
    L += ['### Regions', '', '| From | To | Size | Owner | Evidence |', '|---|---|---:|---|---|']
    for r in regioes(m):
        L.append(f'| `{hx(r[0])}` | `{hx(r[1])}` | {r[1] - r[0]:,} | {r[2]} | {r[3]} |')
    L.append('')
    # blocos do jogo
    L += ['### Game blocks', '',
          'Each block holds whole source files and ends at a known file end. "Possible cuts" is how '
          'many places inside the block could still be a file boundary.', '',
          '| # | From | To | Size | Functions | Ends at | Known files inside | Possible cuts | `.rodata` anchors |',
          '|---:|---|---|---:|---:|---|---|---:|---|']
    n = 0
    for b in blocos:
        if not b['regiao'].startswith('game'):
            continue
        n += 1
        arq = ', '.join(f'`{a}`' for a in b['arquivos']) or ''
        ro = f'`{hx(b["rodata"][0])}`–`{hx(b["rodata"][1])}`' if b['rodata'] else ''
        L.append(f'| {n} | `{hx(b["inicio"])}` | `{hx(b["fim"])}` | {b["fim"] - b["inicio"]:,} | '
                 f'{b["funcoes"]:,} | {MOTIVO.get(b["fim_por"], b["fim_por"])} | {arq} | {b["possiveis"]:,} | {ro} |')
    L.append('')
    # arquivos de fonte
    L += ['### Source paths found in `.rodata`', '',
          '| File | Path string | Functions that use it | Block | Note |', '|---|---|---|---:|---|']
    num_bloco = {}
    nb = 0
    for b in blocos:
        if b['regiao'].startswith('game'):
            nb += 1
            num_bloco[b['inicio']] = nb
    for a, (curto, us) in sorted(m.fontes.items(), key=lambda x: (x[1][1][0] if x[1][1] else 1 << 30, x[0])):
        if not curto.startswith(('src/sys', 'src/tow')):
            continue
        if us:
            fs = ', '.join(f'`{hx(m.funcs[i][0])}`' for i in us)
            b = m.bloco_de[us[0]]
            blk = num_bloco.get(m.va(m.exatos[b]), '')
            nota = ''
        else:
            fs = '(none)'
            blk = bloco_por_rodata(m, a, num_bloco)
            nota = 'string not referenced by code; block from its `.rodata` position'
        L.append(f'| `{curto}` | `{hx(a)}` | {fs} | {blk} | {nota} |')
    ltc = sum(1 for _a, (curto, _u) in m.fontes.items() if not curto.startswith(('src/sys', 'src/tow')))
    L += ['', f'Plus {ltc} LibTomCrypt paths (`src/...c`), one per object; they label the LibTomCrypt region.', '']
    # bibliotecas
    L += ['### Libraries', '', '| Library | First matched | Last matched | Objects matched | Functions matched |',
          '|---|---|---|---:|---:|']
    por_lib = defaultdict(list)
    for va, (lib, obj) in m.objetos.items():
        por_lib[lib].append((va, obj))
    for lib in ('libtomcrypt', 'libstdc++', 'libsupc++', 'libm', 'libgcc', 'libc'):
        xs = sorted(por_lib.get(lib, []))
        if xs:
            L.append(f'| {lib} | `{hx(xs[0][0])}` | `{hx(xs[-1][0])}` | {len({o for _v, o in xs})} | {len(xs)} |')
    L += ['', FIM_MD]
    return '\n'.join(L)


def bloco_por_rodata(m, a, num_bloco):
    div = m.divisao['.rodata']
    for b in range(len(m.exatos) - 1):
        if div[m.exatos[b]][0] <= a < div[m.exatos[b + 1]][1]:
            return num_bloco.get(m.va(m.exatos[b]), '?')
    return '?'


def regioes(m):
    """Regiões de topo: trechos contínuos de uma mesma origem; o que fica entre origens diferentes
    sem prova vira 'unassigned'."""
    classes = [(i, m.regiao_da_funcao(i)) for i in range(len(m.funcs))]
    marcadas = [(i, r) for i, r in classes if r]
    runs = []
    for i, r in marcadas:
        if runs and runs[-1][2] == r:
            runs[-1][1] = i
        else:
            runs.append([i, i, r])
    out = []
    EVID = {'game': 'exports `alfa_*`, static ctors, game source paths',
            'libtomcrypt': 'source paths of LibTomCrypt objects; '
                           f'{sum(1 for o in m.objetos.values() if o[0] == "libtomcrypt")} functions matched',
            'libstdc++': 'matched byte for byte (P-101); exception frames', 'libsupc++': 'matched byte for byte',
            'libm': 'matched byte for byte', 'libgcc': 'matched byte for byte', 'libc': 'matched byte for byte (newlib)'}
    lo_t = m.texto[0]
    for n, (i, j, r) in enumerate(runs):
        ini = lo_t if n == 0 else None
        # o trecho entre a última função do run anterior e a primeira deste
        if n > 0:
            pi, pj, pr = runs[n - 1]
            k_exatos = [k for k in range(pj + 1, i + 1) if m.cortes[k] == 'exato']
            if len(k_exatos) == 1 and all(m.regiao_da_funcao(x) is None for x in range(pj + 1, i)):
                # uma fronteira exata entre os dois: cada lado fica com o seu pedaço
                out[-1][1] = m.va(k_exatos[0])
                ini = m.va(k_exatos[0])
            else:
                fim_ant = m.va(pj + 1)
                out[-1][1] = fim_ant
                if i > pj + 1:
                    n = i - pj - 1
                    com = sum(1 for x in range(pj + 1, i) if x in m.fde)
                    fde = f'{com} with exception frames (not game code)' if com else 'no exception frames'
                    out.append([fim_ant, m.va(i), 'unassigned',
                                f'between {pr} and {r}; {n} function{"s" if n != 1 else ""}, {fde}; '
                                'no exact file end found'])
                ini = m.va(i)
        out.append([ini, m.va(j + 1), r, EVID.get(r, '')])
    out[-1][1] = m.texto[1]
    # junta vizinhos com a mesma origem
    junto = []
    for x in out:
        if junto and junto[-1][2] == x[2]:
            junto[-1][1] = x[1]
        else:
            junto.append(x)
    return junto


def aplicar_md(m, blocos, validacao):
    texto = open(MAPA_MD, encoding='utf-8').read()
    if INICIO_MD not in texto or FIM_MD not in texto:
        sys.exit(f'{MAPA_MD}: faltam os marcadores {INICIO_MD} / {FIM_MD}')
    a, b = texto.index(INICIO_MD), texto.index(FIM_MD) + len(FIM_MD)
    novo = texto[:a] + secao_md(m, blocos, validacao) + texto[b:]
    with open(MAPA_MD, 'w', encoding='utf-8', newline='\n') as f:
        f.write(novo)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--elf', default=os.path.join(RAIZ, 'base', 'EBOOT.elf'))
    ap.add_argument('--aplicar', action='store_true', help='grava symbols/units.csv e o EBOOT_MAP.md')
    ap.add_argument('--validar', action='store_true',
                    help='refaz o mapa sem as trocas de objeto das bibliotecas e conta quantas a cola '
                         'ou a ordem recusariam (cada recusa é um erro do método)')
    ap.add_argument('--cortes', nargs=2, type=lambda x: int(x, 0), metavar=('DE', 'ATE'),
                    help='lista cada corte da faixa e a classe dele')
    a = ap.parse_args()
    if not os.path.exists(a.elf):
        sys.exit(f'falta {a.elf}: rode tools/prepare_base.py (veja 00_READ_FIRST.md)')
    elf = Elf(a.elf)
    m = Mapa(elf)
    blocos = m.blocos()

    c = Counter(m.cortes[1:-1])
    print(f'funções {len(m.funcs)} ({len(m.ctor_sem_funcao)} ctor/dtor que o Ghidra não criou); '
          f'âncoras privadas: {len(m.strings)} strings, {len(m.tabelas)} tabelas de switch, '
          f'{len(m.floats)} floats; descartadas (fora do bloco do dono) {dict(m.fora)}')
    print(f'fontes {len(m.fontes)}; funções de biblioteca casadas {len(m.objetos)}; '
          f'rótulos {len(m.rotulo)} (conflitos {len(m.rotulo_conflito)})')
    print(f'contradições: strings usadas por dois blocos {len(m.strings_entre_arquivos)}, mesmo arquivo dos '
          f'dois lados de um corte exato {len(m.rotulo_cruza_exato)}, âncoras do lado errado nas divisões '
          f'{sum(v[2] for v in m.divisao[".rodata"].values())}')
    print(f'cortes: {dict(c)}; exatos inferidos {len(m.inferidos)}')
    print(f'blocos {len(blocos)} ({sum(1 for b in blocos if b["regiao"].startswith("game"))} do jogo); '
          f'átomos {sum(b["atomos"] for b in blocos)}')
    for r in regioes(m):
        print(f'  {r[0]:08X}-{r[1]:08X} {r[1] - r[0]:9,d} {r[2]}')

    validacao = validar(elf) if a.validar or a.aplicar else None
    if a.validar:
        for secoes, total, recusadas, v in validacao:
            print(f'validação ({"+".join(secoes)}): {total} trocas de objeto conhecidas, escondidas; '
                  f'recusadas {len(recusadas)}')
            if secoes == ('.rodata',):
                for k in recusadas:
                    print(f'   recusada: {v.va(k):08X} {v.cortes[k]}')
    if a.cortes:
        for k in range(len(m.funcs) + 1):
            if a.cortes[0] <= m.va(k) <= a.cortes[1]:
                extra = m.exibir.get(m.rotulo.get(k), '') if k < len(m.funcs) else ''
                nome = m.nomes.get(m.va(k), ('',))[0]
                print(f'  {m.va(k):08X} {m.cortes[k]:9s} {nome} {extra}')
    if a.aplicar:
        gravar_csv(m, blocos)
        aplicar_md(m, blocos, validacao)
        print(f'gravados {os.path.relpath(UNITS_CSV, RAIZ)} ({len(blocos)} blocos) e a seção de '
              f'{os.path.relpath(MAPA_MD, RAIZ)}')


if __name__ == '__main__':
    main()
