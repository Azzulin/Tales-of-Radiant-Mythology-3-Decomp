#!/usr/bin/env python3
"""Leva para o build um lote de candidatos do LLM local que não pedem nada além do próprio arquivo.

Roda no WSL, a partir de rm3-decomp/, com o venv (docs/LOCAL_LLM.md, seção 6):

    ~/rm3-venv/bin/python tools/llm_integrate.py [--saida experiments/llm] [--sem-blocos 1,13,28]
        [--max 50] [--aplicar]

Escolhe, entre as funções IGUAL de <saida>/resultados.csv que ainda não estão no build, as que o
tools/llm_audit.py aprova sem nenhum achado: nem ERRO, nem PENDENTE (tipo novo, declaração nova, primeira
linha), nem AVISO (por exemplo, função apontada por uma vtable). Uma função que pede um tipo ou uma
declaração continua sendo trabalho da revisão, à mão. --sem-blocos pula os blocos do EBOOT_MAP.md que
têm pacote de outra pessoa ou aberto a contribuidores (o NN do T-1NN).

Funções vizinhas no binário, no mesmo bloco, vão para o mesmo arquivo (`decomp/src/unknown/<início>.cpp`):
é o "um arquivo por sequência de funções" das issues de bloco. Cada função leva a linha de comentário
que o candidato trouxe (`// 0x<endereço>, <N> B: <o que faz>`). Só muda a forma, nunca o código:
`(void)` vira `()`, sai o `return;` do fim de uma função void, e uma função vazia é descrita sempre do
mesmo jeito.

Sem --aplicar, mostra os arquivos e o que ficou de fora. Com --aplicar, escreve os .cpp e as linhas de
progress/decompiled.csv. A revisão vem depois, sobre o diff: ler cada função (docs/LOCAL_LLM.md, seção
6), e então configure.py + ninja, check_types.py e progress.py --registrar.
"""
import argparse
import csv
import os
import re
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import llm_audit as A  # noqa: E402
import llm_decomp as L  # noqa: E402

ASSINATURA = 'written by the local LLM loop (docs/LOCAL_LLM.md)'


def bloco_de(f):
    """O NN do arquivo game/blkNN_<endereço>.s de onde a função vem, ou None."""
    m = re.search(r'blk(\d+)_', os.path.basename(f['arquivo']))
    return int(m.group(1)) if m else None


def forma(fonte, va, tam):
    """(linha de comentário, código) do candidato, só com mudanças de forma."""
    linhas = fonte.strip().splitlines()
    cab, corpo = linhas[0].strip(), '\n'.join(linhas[1:]).strip()
    corpo = re.sub(r'\(\s*void\s*\)', '()', corpo)
    corpo = re.sub(r'\n\s*return;\s*\n\}', '\n}', corpo)
    vazio = re.fullmatch(r'extern "C" void (func_[0-9A-F]{8})\(\)\s*\{\s*\}', corpo, re.S)
    if vazio:
        corpo = f'extern "C" void {vazio.group(1)}()\n{{\n}}'
        cab = f'// 0x{va:08X}, {tam} B: does nothing (an empty function).'
    return cab, corpo


def texto_do_arquivo(grupo):
    """O .cpp de uma sequência de funções vizinhas: [(va, função, fonte)]."""
    partes = [forma(fonte, va, f['bytes']) for va, f, fonte in grupo]
    if len(grupo) == 1:
        cab, corpo = partes[0]
        return f'{cab}\n// {ASSINATURA[0].upper()}{ASSINATURA[1:]}.\n#include "unknown.h"\n\n{corpo}\n'
    ini, total = grupo[0][0], sum(f['bytes'] for _v, f, _s in grupo)
    topo = f'// 0x{ini:08X}, {total} B: {len(grupo)} neighbouring functions, {ASSINATURA}.\n#include "unknown.h"\n'
    return topo + ''.join(f'\n{cab}\n{corpo}\n' for cab, corpo in partes)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--saida', default=L.SAIDA, help='a pasta do laço (experiments/llm)')
    ap.add_argument('--sem-blocos', default='', help='blocos do EBOOT_MAP.md a pular: 1,13,28')
    ap.add_argument('--max', type=int, default=50, help='funções por lote (um PR de 20 a 50)')
    ap.add_argument('--aplicar', action='store_true', help='escreve os .cpp e o decompiled.csv')
    a = ap.parse_args()
    fora_blocos = {int(x) for x in a.sem_blocos.split(',') if x.strip()}
    dec = L.decompiladas()
    conhecidos = A.nomes_conhecidos()
    with open(os.path.join(a.saida, 'resultados.csv'), encoding='utf-8') as fh:
        modelo = {int(r['endereco'], 16): r['modelo'] for r in csv.DictReader(fh) if r['status'] == 'IGUAL'}

    aceitos, fora = [], {}
    for va in sorted(modelo):
        if va in dec:
            continue
        if len(aceitos) >= a.max:
            break
        f = L.achar_funcao(va, (L.ASM_JOGO,))
        if f is None:
            fora[va] = 'não é o começo de uma função em decomp/asm/game/'
            continue
        if bloco_de(f) in fora_blocos:
            fora[va] = f'bloco {bloco_de(f)} (--sem-blocos)'
            continue
        caminho = os.path.join(a.saida, 'out', f'{va:08X}', 'melhor.cpp')
        achados = A.auditar(caminho, va, conhecidos)
        if achados:
            fora[va] = '; '.join(f'{n} {m.splitlines()[0]}' for n, m in achados)
            continue
        aceitos.append((va, f, open(caminho, encoding='utf-8').read()))

    grupos = []
    for item in aceitos:
        va, f, _s = item
        ant = grupos[-1][-1] if grupos else None
        if ant and ant[0] + ant[1]['bytes'] == va and bloco_de(ant[1]) == bloco_de(f):
            grupos[-1].append(item)
        else:
            grupos.append([item])

    linhas_csv = []
    for grupo in grupos:
        rel = f'decomp/src/unknown/{grupo[0][0]:08X}.cpp'
        texto = texto_do_arquivo(grupo)
        modelos = ', '.join(sorted({modelo[va] for va, _f, _s in grupo}))
        print(f'==== {rel}  (bloco {bloco_de(grupo[0][1])}; {modelos})\n{texto}')
        linhas_csv += [(va, f['bytes'], rel) for va, f, _s in grupo]
        if a.aplicar:
            with open(os.path.join(L.RAIZ, rel), 'w', encoding='utf-8', newline='\n') as fh:
                fh.write(texto)
    for va, motivo in sorted(fora.items()):
        print(f'fora 0x{va:08X}: {motivo}')
    print(f'{len(aceitos)} funções em {len(grupos)} arquivos; {len(fora)} ficaram de fora'
          + ('' if a.aplicar else ' (sem --aplicar: nada foi escrito)'))
    if a.aplicar and linhas_csv:
        with open(L.DECOMPILADAS, encoding='utf-8') as fh:
            rows = list(csv.reader(fh))
        corpo = rows[1:] + [[f'0x{va:08X}', str(t), rel] for va, t, rel in linhas_csv]
        corpo.sort(key=lambda r: int(r[0], 16))
        with open(L.DECOMPILADAS, 'w', encoding='utf-8', newline='\n') as fh:
            csv.writer(fh, lineterminator='\n').writerows([rows[0]] + corpo)


if __name__ == '__main__':
    main()
