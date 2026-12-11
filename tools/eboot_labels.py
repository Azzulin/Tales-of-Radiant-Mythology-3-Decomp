#!/usr/bin/env python3
"""Gera symbols/eboot.csv: os rótulos que o EBOOT entrega sem decompilar nada (Fase 1.2).

Fontes, cada uma marcada na coluna `fonte`:
  stub_sony   stubs de importação da Sony (.sceStub.text), nomeados pela tabela de NIDs do PPSSPP
  stub_prx    stubs que chamam os battle_prx (uma função de cada módulo)
  libc_sha1   exportações da sceLibc cujo NID bate com o SHA-1 de um nome da libc
  exp_alfa    exportações de EXP_ALFASYSTEM (a API dos módulos de batalha): endereço exato, sem nome
  eh_frame    início e tamanho exatos pelas FDE do .eh_frame (só cria função, não dá nome)
  manual      nome dado à mão por quem contribui (symbols/manual_names.csv, via
              ghidra/scripts/Rm3ExportNames.java + tools/manual_names.py). Substitui nome
              provisório; nunca substitui nome verificado (avisa)
  casado_<lib>  função idêntica byte a byte a uma função de biblioteca compilada (Fase 1.4:
              experiments/compiler/results/*.csv). Só entra casamento 1:1 (um nome, um
              endereço) e de pelo menos 12 bytes: uma função de 8 B (`jr ra; nop`) é igual a
              qualquer função vazia do jogo (T-03 achou `__clear_cache` em 0x08804D7C). Numa exportação da sceLibc ainda sem nome, o nome casado só entra se o
              SHA-1 dele bater com o NID (fonte libc_sha1_casado)

    py -X utf8 tools/eboot_labels.py [--elf base/EBOOT.elf] [--nids symbols/nids_ppsspp_v1.20.4.csv]

Saída: vaddr,nome,tipo,tamanho,fonte  (tipo = func | dado). Só leitura sobre o ELF.
"""
import argparse
import collections
import csv
import glob
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
CASAMENTO_MINIMO = 12  # bytes; abaixo disso o casamento só vale se o NID da sceLibc confirmar
from eboot_survey import ELF_SIZE, LIBC, Elf, bibliotecas, nid  # noqa: E402

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')


def stubs(elf, nomes_sony):
    """Cada registro de .lib.stub aponta para a tabela de NIDs e para os stubs de 8 bytes."""
    s = elf.secoes['.lib.stub']
    off, fim = s['off'], s['off'] + s['tam']
    while off < fim:
        nome_p, _v, _a, entlen, _nvar, nfunc, tab_nid, tab_stub = struct.unpack_from(
            '<IHHBBHII', elf.d, off)
        if entlen == 0:
            break
        lib = elf.cstr(nome_p)
        sony = lib.startswith('sce') or lib[0].isupper()
        for j in range(nfunc):
            n = elf.u32(tab_nid + 4 * j)
            va = tab_stub + 8 * j
            if sony:
                nome = nomes_sony.get(n, f'{lib}_{n:08X}')
                yield va, nome, 'stub_sony' if n in nomes_sony else 'stub_sony_sem_nome'
            else:
                yield va, f'prx_{lib}_{n:08X}', 'stub_prx'
        off += entlen * 4


def exportacoes(elf):
    tabela = {nid(n): n for n in LIBC}
    for lib, nfunc, nvar, tab in bibliotecas(elf, '.lib.ent', 'ent'):
        n = nfunc + nvar
        for i in range(n):
            x = elf.u32(tab + 4 * i)
            va = elf.u32(tab + 4 * (n + i))
            tipo = 'func' if i < nfunc else 'dado'
            if lib == 'sceLibc':
                if x in tabela:
                    yield va, tabela[x], tipo, 'libc_sha1'
                else:
                    yield va, f'libc_{x:08X}', tipo, 'libc_sem_nome'
            elif lib == 'EXP_ALFASYSTEM':
                yield va, f'alfa_{x:08X}', tipo, 'exp_alfa'
            # o módulo "(modulo)" exporta module_start/module_info: o Ghidra já marca o entry


def fdes(elf):
    """Lê as FDE do .eh_frame (ponteiros absolutos: a CIE do GCC/PSP não usa codificação pcrel)."""
    eh = elf.secoes['.eh_frame']
    d, base = elf.d, eh['off']
    o = 0
    while o + 8 <= eh['tam']:
        ln, cid = struct.unpack_from('<II', d, base + o)
        if ln == 0:
            break
        if cid != 0:
            ini, tam = struct.unpack_from('<II', d, base + o + 8)
            yield ini, tam
        o += 4 + ln


def casamentos(padroes):
    """Lê os CSVs de casamento e devolve {vaddr: (nome, lib, bytes)} só para os casos 1:1."""
    por_va, por_nome, info = collections.defaultdict(set), collections.defaultdict(set), {}
    for padrao in padroes:
        for f in sorted(glob.glob(padrao)):
            base = os.path.basename(f)
            lib = base.split('_')[-1][:-4] if base.startswith('libs_') else base.split('_')[0]
            with open(f, encoding='utf-8') as fh:
                for r in csv.DictReader(fh):
                    if r['resultado'] != 'IGUAL':
                        continue
                    va = int(r['vaddr'], 16)
                    por_va[va].add(r['funcao'])
                    por_nome[(lib, r['funcao'])].add(va)
                    info[(va, r['funcao'])] = (lib, int(r['bytes']))
    out = {}
    for va, nomes in por_va.items():
        if len(nomes) == 1:
            n = next(iter(nomes))
            lib, tam = info[(va, n)]
            if len(por_nome[(lib, n)]) == 1:
                out[va] = (n, lib, tam)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--elf', default=os.path.join(RAIZ, 'base', 'EBOOT.elf'))
    ap.add_argument('--nids', default=os.path.join(RAIZ, 'symbols', 'nids_ppsspp_v1.20.4.csv'))
    ap.add_argument('--saida', default=os.path.join(RAIZ, 'symbols', 'eboot.csv'))
    res = os.path.join(RAIZ, 'experiments', 'compiler', 'results')
    ap.add_argument('--casamentos', nargs='*',
                    default=[os.path.join(res, 'libs_1.7.1_*.csv'),
                             os.path.join(res, 'ltc_sony-1.7.1_O3.csv')],
                    help='CSVs de match_object.py (glob); vazio = não usar')
    a = ap.parse_args()

    elf = Elf(open(a.elf, 'rb').read()[:ELF_SIZE])
    with open(a.nids, encoding='utf-8') as fh:
        nomes_sony = {int(r['nid'], 16): r['nome'] for r in csv.DictReader(fh)}

    linhas = {}

    def por(va, nome, tipo, tam, fonte):
        # a primeira fonte com nome ganha; FDE só acrescenta tamanho
        if va in linhas:
            if tam and not linhas[va][2]:
                linhas[va][2] = tam
            return
        linhas[va] = [nome, tipo, tam, fonte]

    for va, nome, fonte in stubs(elf, nomes_sony):
        por(va, nome, 'func', 8, fonte)
    for va, nome, tipo, fonte in exportacoes(elf):
        por(va, nome, tipo, 0, fonte)
    # casamentos por código: preenchem endereços sem nome ou com nome provisório
    provisorio = ('alfa_', 'prx_', 'libc_')
    confirmados = conflitos = pequenos = 0
    tab_nid = {}
    for lib, nfunc, nvar, tab in bibliotecas(elf, '.lib.ent', 'ent'):
        if lib == 'sceLibc':
            n = nfunc + nvar
            for i in range(n):
                tab_nid[elf.u32(tab + 4 * (n + i))] = elf.u32(tab + 4 * i)
    for va, (nome, lib, tam) in sorted(casamentos(a.casamentos).items()):
        if va in linhas:
            atual, _tipo, _t, fonte = linhas[va]
            if fonte == 'libc_sem_nome':
                if nid(nome) == tab_nid.get(va):
                    linhas[va] = [nome, 'func', tam, 'libc_sha1_casado']
                    confirmados += 1
                else:
                    conflitos += 1  # o nome exportado é outro (alias): fica o provisório
            elif atual.startswith(provisorio) and fonte != 'libc_sha1':
                if tam < CASAMENTO_MINIMO:
                    pequenos += 1
                    continue
                linhas[va] = [nome, 'func', tam, f'casado_{lib}']
            elif atual != nome:
                conflitos += 1
        elif tam < CASAMENTO_MINIMO:
            pequenos += 1
        else:
            linhas[va] = [nome, 'func', tam, f'casado_{lib}']
    # nomes dados à mão: substituem provisórios, nunca nomes verificados
    manuais = os.path.join(RAIZ, 'symbols', 'manual_names.csv')
    n_manuais = 0
    if os.path.exists(manuais):
        with open(manuais, encoding='utf-8') as fh:
            for r in csv.DictReader(fh):
                va, nome = int(r['vaddr'], 16), r['nome']
                if va not in linhas:
                    linhas[va] = [nome, 'func', 0, 'manual']
                    n_manuais += 1
                    continue
                atual, tipo, tam_atual, fonte = linhas[va]
                if atual.startswith(provisorio) or fonte in ('eh_frame', 'libc_sem_nome'):
                    linhas[va] = [nome, tipo, tam_atual, 'manual']
                    n_manuais += 1
                elif atual != nome:
                    print(f'  aviso: nome manual {nome} em 0x{va:08X} ignorado; o nome verificado é {atual}')
    txt = elf.secoes['.text']
    fora = 0
    for ini, tam in fdes(elf):
        if txt['vaddr'] <= ini < txt['vaddr'] + txt['tam']:
            por(ini, f'FUN_{ini:08x}', 'func', tam, 'eh_frame')
        else:
            fora += 1

    os.makedirs(os.path.dirname(a.saida), exist_ok=True)
    with open(a.saida, 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh, lineterminator='\n')
        w.writerow(['vaddr', 'nome', 'tipo', 'tamanho', 'fonte'])
        for va in sorted(linhas):
            nome, tipo, tam, fonte = linhas[va]
            w.writerow([f'0x{va:08X}', nome, tipo, tam, fonte])

    cont = {}
    for nome, tipo, tam, fonte in linhas.values():
        cont[fonte] = cont.get(fonte, 0) + 1
    print(f'{len(linhas)} rótulos -> {a.saida}')
    for k in sorted(cont):
        print(f'  {k:20s} {cont[k]}')
    if fora:
        print(f'  ({fora} FDE fora do .text ignoradas)')
    print(f'  nomes manuais aplicados: {n_manuais}')
    print(f'  casamentos: {confirmados} exportações da sceLibc nomeadas e confirmadas pelo NID; '
          f'{conflitos} conflitos (mantido o nome anterior); {pequenos} com menos de {CASAMENTO_MINIMO} bytes '
          f'sem NID que confirme (ignorados)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
