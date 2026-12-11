#!/usr/bin/env python3
"""Extrai a tabela NID -> nome das funções da Sony do código-fonte do PPSSPP (Fase 1.2).

O PPSSPP emula cada função do sistema e a registra com o NID e o nome oficial
(`{0x984C27E7, &Wrap..., "sceDisplayWaitVblankStart", ...}` em Core/HLE/*.cpp). Fixar a versão
torna o resultado reproduzível. Usa só a biblioteca padrão; baixa ~100 arquivos de texto.

    py -X utf8 ferramentas/nids_ppsspp.py [--tag v1.20.4] [--saida simbolos/nids_ppsspp_v1.20.4.csv]
"""
import argparse
import csv
import json
import os
import re
import sys
import urllib.request

UA = {'User-Agent': 'rm3-decomp'}
RE_FUNC = re.compile(r'\{\s*0[xX]([0-9A-Fa-f]{8})\s*,\s*[^,{}]+?,\s*"([A-Za-z_][A-Za-z0-9_]*)"')
RE_TABELA = re.compile(r'HLEFunction\s+(\w+)\s*\[\]')


def baixar(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return r.read().decode('utf-8', 'replace')


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--tag', default='v1.20.4', help='versão do PPSSPP (a mesma usada nos testes)')
    ap.add_argument('--saida')
    a = ap.parse_args()
    raiz = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
    saida = a.saida or os.path.join(raiz, 'simbolos', f'nids_ppsspp_{a.tag}.csv')

    lista = json.loads(baixar(
        f'https://api.github.com/repos/hrydgard/ppsspp/contents/Core/HLE?ref={a.tag}'))
    fontes = sorted(x['name'] for x in lista if x['name'].endswith('.cpp'))
    print(f'{len(fontes)} arquivos .cpp em Core/HLE ({a.tag})')

    linhas, nomes_por_nid = [], {}
    for nome_arq in fontes:
        s = baixar(f'https://raw.githubusercontent.com/hrydgard/ppsspp/{a.tag}/Core/HLE/{nome_arq}')
        # cada tabela HLEFunction X[] vai até o próximo "};"
        for m in RE_TABELA.finditer(s):
            fim = s.find('};', m.end())
            for f in RE_FUNC.finditer(s, m.end(), fim):
                nid = int(f.group(1), 16)
                linhas.append((f'0x{nid:08X}', f.group(2), m.group(1), nome_arq))
                nomes_por_nid.setdefault(nid, set()).add(f.group(2))

    conflitos = {n: v for n, v in nomes_por_nid.items() if len(v) > 1}
    os.makedirs(os.path.dirname(saida), exist_ok=True)
    with open(saida, 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh, lineterminator='\n')
        w.writerow(['nid', 'nome', 'tabela_ppsspp', 'arquivo'])
        w.writerows(sorted(set(linhas)))
    print(f'{len(set(linhas))} entradas, {len(nomes_por_nid)} NIDs distintos, '
          f'{len(conflitos)} NIDs com mais de um nome -> {saida}')
    for n, v in list(conflitos.items())[:10]:
        print(f'  conflito 0x{n:08X}: {sorted(v)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
