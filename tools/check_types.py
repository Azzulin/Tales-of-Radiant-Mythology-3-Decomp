#!/usr/bin/env python3
"""Confere as regras dos tipos compartilhados (T-60, CONVENTIONS.md "Types").

Só biblioteca padrão; só lê. Roda no CI.

    py -3 -X utf8 tools/check_types.py

Regras conferidas:
  1. nenhum `.cpp`/`.c` do jogo (`decomp/src/`, fora `src/lib/`) define um tipo (`struct`, `class`,
     `union` com corpo): todo tipo mora num cabeçalho de `decomp/include/`;
  2. cada tipo é definido uma vez só em `decomp/include/` (fora os cabeçalhos originais de bibliotecas,
     `include/libtomcrypt/` e `include/libc/`);
  3. cada visão parcial `include/unknown/UnkXXXXXXXX.h` define exatamente o tipo com o nome do arquivo;
  4. duas visões não podem ter a mesma vtable: o comentário de uma visão com vtable diz "vtable slots
     start at 0x…" ou "vtable slots at 0x…", e o endereço não se repete;
  5. `include/unknown.h` inclui todos os cabeçalhos de `include/unknown/`.
Sai 1 e lista os problemas, se houver.
"""
import os
import re
import sys

RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
INCLUDE = os.path.join(RAIZ, 'decomp', 'include')
SRC = os.path.join(RAIZ, 'decomp', 'src')
BIBLIOTECAS = ('libtomcrypt', 'libc')   # cabeçalhos originais de terceiros: fora das regras

DEFINICAO = re.compile(r'^\s*(?:typedef\s+)?(struct|class|union)\s+([A-Za-z_]\w*)\b[^;()]*\{', re.M)
VTABLE = re.compile(r'vtable slots (?:start )?at (0x[0-9A-Fa-f]{8})')
INCLUI = re.compile(r'^\s*#\s*include\s+"([^"]+)"', re.M)


def sem_comentarios(texto):
    texto = re.sub(r'/\*.*?\*/', lambda m: '\n' * m.group(0).count('\n'), texto, flags=re.S)
    return re.sub(r'//[^\n]*', '', texto)


def arquivos(raiz, exts, pular=()):
    for p, ds, ns in os.walk(raiz):
        rel = os.path.relpath(p, raiz).replace(os.sep, '/')
        if rel.split('/')[0] in pular:
            ds[:] = []
            continue
        for n in sorted(ns):
            if n.endswith(exts):
                yield os.path.join(p, n), (n if rel == '.' else f'{rel}/{n}')


def conferir():
    problemas = []
    # 1. nenhum tipo definido num fonte do jogo
    for caminho, rel in arquivos(SRC, ('.c', '.cpp'), pular=('lib',)):
        texto = sem_comentarios(open(caminho, encoding='utf-8').read())
        for m in DEFINICAO.finditer(texto):
            linha = texto[:m.start()].count('\n') + 1
            problemas.append(f'src/{rel}:{linha}: define o tipo {m.group(2)}; tipos ficam em decomp/include/')
    # 2-4. uma definição por tipo; visão = nome do arquivo; uma visão por vtable
    onde = {}
    vtables = {}
    for caminho, rel in arquivos(INCLUDE, ('.h',), pular=BIBLIOTECAS):
        bruto = open(caminho, encoding='utf-8').read()
        texto = sem_comentarios(bruto)
        tipos = [m.group(2) for m in DEFINICAO.finditer(texto)]
        for t in tipos:
            if t in onde:
                problemas.append(f'include/{rel}: {t} já é definido em include/{onde[t]}')
            onde.setdefault(t, rel)
        if rel.startswith('unknown/Unk'):
            esperado = os.path.splitext(os.path.basename(rel))[0]
            if tipos != [esperado]:
                problemas.append(f'include/{rel}: tem de definir só {esperado} (define: {", ".join(tipos) or "nada"})')
            for va in VTABLE.findall(bruto)[:1]:  # a primeira menção é a vtable da própria visão
                va = va.upper().replace('0X', '0x')
                if va in vtables:
                    problemas.append(f'include/{rel}: a vtable {va} já é a de include/{vtables[va]}: são o '
                                     'mesmo tipo, junte as duas visões (CONVENTIONS.md)')
                vtables.setdefault(va, rel)
    # 5. o unknown.h inclui todas as visões
    indice = os.path.join(INCLUDE, 'unknown.h')
    incluidos = set(INCLUI.findall(open(indice, encoding='utf-8').read())) if os.path.exists(indice) else set()
    for _c, rel in arquivos(os.path.join(INCLUDE, 'unknown'), ('.h',)):
        if f'unknown/{rel}' not in incluidos:
            problemas.append(f'include/unknown.h: falta #include "unknown/{rel}"')
    return problemas, len(onde)


def main():
    problemas, n = conferir()
    for p in problemas:
        print(p)
    print(f'{n} tipos em decomp/include/; {len(problemas)} problemas')
    sys.exit(1 if problemas else 0)


if __name__ == '__main__':
    main()
