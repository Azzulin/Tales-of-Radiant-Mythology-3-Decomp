#!/usr/bin/env python3
"""Gera simbolos/eboot.csv: os rótulos que o EBOOT entrega sem decompilar nada (Fase 1.2).

Fontes, cada uma marcada na coluna `fonte`:
  stub_sony   stubs de importação da Sony (.sceStub.text), nomeados pela tabela de NIDs do PPSSPP
  stub_prx    stubs que chamam os battle_prx (uma função de cada módulo)
  libc_sha1   exportações da sceLibc cujo NID bate com o SHA-1 de um nome da libc
  exp_alfa    exportações de EXP_ALFASYSTEM (a API dos módulos de batalha): endereço exato, sem nome
  eh_frame    início e tamanho exatos pelas FDE do .eh_frame (só cria função, não dá nome)

    py -X utf8 ferramentas/rotulos_eboot.py [--elf base/EBOOT.elf] [--nids simbolos/nids_ppsspp_v1.20.4.csv]

Saída: vaddr,nome,tipo,tamanho,fonte  (tipo = func | dado). Só leitura sobre o ELF.
"""
import argparse
import csv
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from eboot_levantamento import ELF_SIZE, LIBC, Elf, bibliotecas, nid  # noqa: E402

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


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--elf', default=os.path.join(RAIZ, 'base', 'EBOOT.elf'))
    ap.add_argument('--nids', default=os.path.join(RAIZ, 'simbolos', 'nids_ppsspp_v1.20.4.csv'))
    ap.add_argument('--saida', default=os.path.join(RAIZ, 'simbolos', 'eboot.csv'))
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
    return 0


if __name__ == '__main__':
    sys.exit(main())
