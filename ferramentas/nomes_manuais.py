#!/usr/bin/env python3
"""Junta nomes de função dados à mão (exportados do Ghidra) em simbolos/nomes_manuais.csv.

    py -X utf8 ferramentas/nomes_manuais.py --importar meus_nomes.csv     # mescla
    py -X utf8 ferramentas/nomes_manuais.py --verificar                    # só confere o arquivo (CI)

Regras, para que o arquivo continue revisável num pull request:
  - uma linha por endereço, ordenado por endereço, `vaddr,nome`;
  - o nome é um identificador C/C++ (`[A-Za-z_][A-Za-z0-9_:~<>,]*`, aceita `Classe::metodo`);
  - endereço que já tem outro nome é CONFLITO: o nome existente fica e o conflito é listado. Resolva
    na conversa do pull request e edite o arquivo à mão;
  - nome que já existe em outro endereço é avisado (pode ser sobrecarga legítima, pode ser erro);
  - um nome manual não substitui um nome verificado (importação da Sony, SHA-1 da libc, casamento
    byte a byte): isso é decidido em ferramentas/rotulos_eboot.py, que avisa.
"""
import argparse
import csv
import os
import re
import sys

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
ARQ = os.path.join(RAIZ, 'simbolos', 'nomes_manuais.csv')
NOME = re.compile(r'^[A-Za-z_][A-Za-z0-9_:~<>,]*$')
PROVISORIO = re.compile(r'^(FUN_|alfa_|prx_|libc_[0-9A-F]{8}$|thunk_|LAB_)')


def ler(caminho):
    out = {}
    if os.path.exists(caminho):
        with open(caminho, encoding='utf-8') as fh:
            for r in csv.DictReader(fh):
                out[int(r['vaddr'], 16)] = r['nome'].strip()
    return out


def problemas(nomes):
    erros = []
    for va, n in nomes.items():
        if not NOME.match(n):
            erros.append(f'0x{va:08X}: nome inválido {n!r}')
        elif PROVISORIO.match(n):
            erros.append(f'0x{va:08X}: {n} é um nome provisório, não manual')
    return erros


def gravar(nomes):
    os.makedirs(os.path.dirname(ARQ), exist_ok=True)
    with open(ARQ, 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh, lineterminator='\n')
        w.writerow(['vaddr', 'nome'])
        for va in sorted(nomes):
            w.writerow([f'0x{va:08X}', nomes[va]])


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument('--importar', help='CSV exportado por ghidra/scripts/Rm3ExportaNomes.java')
    g.add_argument('--verificar', action='store_true')
    a = ap.parse_args()

    atual = ler(ARQ)
    if a.verificar:
        erros = problemas(atual)
        bruto = open(ARQ, encoding='utf-8').read() if os.path.exists(ARQ) else ''
        esperado = 'vaddr,nome\n' + ''.join(f'0x{va:08X},{atual[va]}\n' for va in sorted(atual))
        if bruto and bruto != esperado:
            erros.append('arquivo fora do formato canônico (rode --importar com um CSV vazio para normalizar)')
        for e in erros:
            print(e)
        print(f'{len(atual)} nomes manuais; {len(erros)} problemas')
        return 1 if erros else 0

    novos = ler(a.importar)
    erros = problemas(novos)
    if erros:
        for e in erros:
            print(e)
        print('nada importado: corrija os nomes acima no Ghidra e exporte de novo')
        return 1
    acrescentados = iguais = 0
    conflitos = []
    for va, n in sorted(novos.items()):
        if va not in atual:
            atual[va] = n
            acrescentados += 1
        elif atual[va] == n:
            iguais += 1
        else:
            conflitos.append(f'0x{va:08X}: já é {atual[va]!r}, a importação diz {n!r}')
    por_nome = {}
    for va, n in atual.items():
        por_nome.setdefault(n, []).append(va)
    repetidos = {n: v for n, v in por_nome.items() if len(v) > 1}
    gravar(atual)
    print(f'{acrescentados} nomes novos, {iguais} já iguais, {len(conflitos)} conflitos -> {ARQ}')
    for c in conflitos:
        print('  CONFLITO ' + c)
    for n, v in repetidos.items():
        print(f'  aviso: {n} em {len(v)} endereços: ' + ', '.join(f'0x{x:08X}' for x in sorted(v)))
    return 1 if conflitos else 0


if __name__ == '__main__':
    sys.exit(main())
