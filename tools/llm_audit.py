#!/usr/bin/env python3
"""Auditoria mecânica de um candidato do LLM local, antes da revisão e da entrada no build.

Só leitura (compila numa pasta temporária do Linux). Roda no WSL, a partir de rm3-decomp/:

    ~/rm3-venv/bin/python tools/llm_audit.py experiments/llm/out/0880B624/melhor.cpp [--endereco 0x0880B624]
    ~/rm3-venv/bin/python tools/llm_audit.py --todos

--todos audita o melhor.cpp de cada função IGUAL de experiments/llm/resultados.csv que ainda não está
em progress/decompiled.csv. Sem --endereco, o endereço vem do nome da pasta (out/<endereço>/).

Não confia no laço (tools/llm_decomp.py): compila e compara de novo, do zero. Depois confere o que a
comparação ignora e as regras do projeto. Cada achado tem um nível:
  ERRO      o candidato não serve como está (não casa, nome que aponta para outro endereço, construção
            proibida). Volta para o laço ou para a revisão.
  PENDENTE  casa, mas falta trabalho antes do build (CONVENTIONS.md, "Types", T-60): cada tipo no seu
            cabeçalho include/unknown/UnkXXXXXXXX.h (ou juntar as duas visões, se o tipo já existe),
            declarações em include/unknown/functions.h, o comentário da primeira linha.
  AVISO     para o revisor olhar: assinatura diferente da que os cabeçalhos já têm, nome sem endereço
            conhecido, dados próprios, função apontada por dados (vtable?), construções com cara de
            "casamento forçado".
Código de saída: 0 se nenhum candidato tem ERRO, 1 se algum tem.
"""
import argparse
import csv
import os
import re
import sys
import tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import elf_obj  # noqa: E402
import llm_decomp as L  # noqa: E402
import splat_config  # noqa: E402
import unit_map  # noqa: E402

RE_NOME_END = re.compile(r'^(?:func|D|jtbl)_([0-9A-F]{8})$')
PROIBIDOS = [  # (regex no fonte sem comentários e sem strings, motivo)
    (r'\basm\b|__asm', 'assembly embutido'),
    (r'\bregister\b', 'variável register'),
    (r'#\s*pragma', '#pragma'),
    (r'\bvolatile\b', 'volatile'),
    (r'__attribute__', '__attribute__'),
    (r'\bgoto\b', 'goto'),
]
SUSPEITOS = [  # construções que costumam ser casamento forçado: o revisor decide
    (r'\bdo\s*\{[^{}]*\}\s*while\s*\(\s*0\s*\)', 'do { } while (0)'),
    (r'\(void\)\s*\w+\s*;', 'expressão descartada com (void)'),
    (r'\bif\s*\(\s*0\s*\)|\bif\s*\(\s*1\s*\)', 'if (0) / if (1)'),
    (r'[+-]\s*0\s*[;)]', 'soma de zero'),
]


def sem_comentarios(fonte, strings=True):
    """O fonte sem comentários e, com strings=True, com o conteúdo das strings apagado (para que um
    "asm" dentro de uma string não conte). O `extern "C"` precisa das strings: strings=False."""
    fonte = re.sub(r'/\*.*?\*/', ' ', fonte, flags=re.S)
    fonte = re.sub(r'//[^\n]*', '', fonte)
    return re.sub(r'"(?:\\.|[^"\\])*"', '""', fonte) if strings else fonte


def nomes_conhecidos():
    """{nome: endereço} de symbols/eboot.csv e symbols/manual_names.csv."""
    out = {}
    for arq, col in (('eboot.csv', 'nome'), ('manual_names.csv', 'nome')):
        caminho = os.path.join(L.RAIZ, 'symbols', arq)
        if os.path.exists(caminho):
            with open(caminho, encoding='utf-8') as fh:
                for r in csv.DictReader(fh):
                    out.setdefault(r[col], int(r['vaddr'], 16))
    return out


_PONTEIROS = {}


def apontada_por_dados(elf, va):
    """[(seção, endereço)] das palavras de .rodata/.data do original que valem `va`."""
    if not _PONTEIROS:
        for sec in ('.rodata', '.data'):
            if sec in elf.secoes:
                lo, hi = elf.secoes[sec]
                for p in range(lo, hi - 3, 4):
                    _PONTEIROS.setdefault(elf.u32(p), []).append((sec, p))
    return _PONTEIROS.get(va, [])


def auditar(caminho, va, conhecidos):
    """[(nível, mensagem)] de um candidato."""
    achados = []
    f = L.achar_funcao(va, (L.ASM_JOGO, L.ASM_ESPERADO))
    if f is None:
        return [('ERRO', f'0x{va:08X} não é o começo de uma função no asm do splat')]
    fonte = open(caminho, encoding='utf-8').read()
    elf = unit_map.Elf(L.ELF)
    alvo = list(elf.palavras(va, f['bytes'] // 4))
    _asm, alvo_txt = L.asm_para_prompt(f)

    with tempfile.TemporaryDirectory(prefix='rm3audit_') as tmp:
        # 1. casa? (de novo, do zero, com as constantes float conferidas)
        res = L.avaliar(fonte, f, alvo, alvo_txt, tmp)
        if not res['igual']:
            return [('ERRO', 'não casa: ' + res['feedback'].splitlines()[0])]
        obj, _msg = L.compilar(fonte, va, tmp, constantes=True)
        o = elf_obj.Objeto(obj)
        simb, texto, _funcs = L.secao_da_funcao(o, f['nome'])
        if texto['tam'] != f['bytes']:
            achados.append(('ERRO', f"{texto['nome']} tem {texto['tam']} bytes e a função {f['bytes']}"))

        # 2. cada nome usado aponta para o endereço que o original tem no mesmo lugar?
        rels = splat_config.relocacoes(o, texto, va - simb['valor'], elf)
        vistos = set()
        for s, adendo, final, off in rels:
            if s['secao'] != 0 or not s['nome'] or s['nome'] in vistos:
                continue
            vistos.add(s['nome'])
            real = (final - adendo) & 0xFFFFFFFF
            m = RE_NOME_END.match(s['nome'])
            if m:
                if int(m.group(1), 16) != real:
                    achados.append(('ERRO', f"{s['nome']} aponta para 0x{real:08X} no original "
                                            f"(+0x{off:X}): o nome diz outro endereço"))
            elif s['nome'] in conhecidos:
                if conhecidos[s['nome']] != real:
                    achados.append(('ERRO', f"{s['nome']} é 0x{conhecidos[s['nome']]:08X} em symbols/, "
                                            f"mas o original usa 0x{real:08X} (+0x{off:X})"))
            else:
                achados.append(('AVISO', f"{s['nome']}: nome sem endereço conhecido; o original usa "
                                         f"0x{real:08X} (+0x{off:X})"))
        dados = [(n, t) for n, t in o.alocadas()
                 if not elf_obj.eh_codigo(n) and not n.startswith('.rodata.cst')]
        if dados:
            achados.append(('AVISO', 'o arquivo tem dados próprios (' +
                            ', '.join(f'{n} {t} B' for n, t in dados) +
                            '): o configure.py confere no original quando entrar no build'))

    # 3. a função é apontada por dados do original? Então talvez seja um membro virtual (uma vtable a
    # aponta) ou entre numa tabela de ponteiros: o revisor decide se fica como func_X com extern "C"
    refs = apontada_por_dados(elf, va)
    if refs:
        achados.append(('AVISO', 'o original aponta para esta função a partir de dados (' +
                        ', '.join(f'{s} 0x{r:08X}' for s, r in refs[:4]) + (' ...' if len(refs) > 4 else '') +
                        '): se for uma vtable, a função é um membro virtual (CONVENTIONS.md, "Linkage")'))

    # 4. regras do projeto no fonte
    limpo = sem_comentarios(fonte)
    for rx, motivo in PROIBIDOS:
        if re.search(rx, limpo):
            achados.append(('ERRO', f'construção proibida: {motivo}'))
    for rx, motivo in SUSPEITOS:
        if re.search(rx, limpo):
            achados.append(('AVISO', f'conferir se não é casamento forçado: {motivo}'))
    if re.search(r'#\s*include', limpo):
        achados.append(('AVISO', 'o candidato tem #include: o laço compila sem include/'))
    if re.search(r'NON_MATCHING|#\s*if\s+0', limpo):
        achados.append(('AVISO', 'tem #ifdef NON_MATCHING ou #if 0'))
    primeira = fonte.lstrip().splitlines()[0] if fonte.strip() else ''
    if not re.match(rf'//\s*0x{va:08X},\s*{f["bytes"]}\s*B:\s*\S', primeira, re.I):
        achados.append(('PENDENTE', f'primeira linha deve ser `// 0x{va:08X}, {f["bytes"]} B: <o que faz>`'))

    tipos_h, decls_h = L.ler_includes()
    tipos_h, decls_h = {n: x for n, _k, x in tipos_h}, dict(decls_h)
    for m in re.finditer(r'^\s*(struct|class|union|enum)\s+(\w+)\b[^;()]*\{', limpo, re.M):
        nome = m.group(2)
        if nome in tipos_h:
            achados.append(('PENDENTE', f'{m.group(1)} {nome} já existe em include/: juntar as duas visões '
                                        '(CONVENTIONS.md, "Two views of one type"), não redefinir'))
        else:
            achados.append(('PENDENTE', f'{m.group(1)} {nome}: criar include/unknown/{nome}.h (um tipo por '
                                        'cabeçalho, RM3_OFFSET por campo) e incluí-lo no unknown.h'))
            if not re.fullmatch(r'Unk[0-9A-F]{8}\w*', nome):
                achados.append(('AVISO', f'{nome}: um tipo sem nome conhecido se chama UnkXXXXXXXX '
                                         '(CONVENTIONS.md, "The name of an unknown view")'))
    for m in re.finditer(r'^\s*extern\s+"C"\s+([^{;]*?\b(\w+)\s*(?:\([^;]*\))?\s*;)',
                         sem_comentarios(fonte, strings=False), re.M):
        nome = m.group(2)
        decl = re.sub(r'\s+', ' ', 'extern "C" ' + m.group(1)).strip()
        if nome in decls_h:
            if re.sub(r'\s+', '', decls_h[nome]) != re.sub(r'\s+', '', decl):
                achados.append(('AVISO', f'{nome}: assinatura diferente da de include/unknown/functions.h\n'
                                         f'      functions.h: {decls_h[nome]}\n      candidato:   {decl}'))
        elif nome != f['nome']:
            achados.append(('PENDENTE', f'{nome}: declaração nova, vai para include/unknown/functions.h, '
                                        'em ordem de endereço'))
    return achados


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('candidato', nargs='?')
    ap.add_argument('--endereco', type=lambda x: int(x, 0))
    ap.add_argument('--todos', action='store_true')
    a = ap.parse_args()

    if a.todos:
        res = os.path.join(L.SAIDA, 'resultados.csv')
        if not os.path.exists(res):
            sys.exit(f'{res} não existe: rode antes tools/llm_decomp.py rodar --aplicar')
        dec = L.decompiladas()
        with open(res, encoding='utf-8') as fh:
            vas = sorted({int(r['endereco'], 16) for r in csv.DictReader(fh) if r['status'] == 'IGUAL'})
        alvos = [(os.path.join(L.SAIDA, 'out', f'{va:08X}', 'melhor.cpp'), va) for va in vas if va not in dec]
    elif a.candidato:
        va = a.endereco
        if va is None:
            m = re.search(r'([0-9A-Fa-f]{8})', os.path.basename(os.path.dirname(os.path.abspath(a.candidato))))
            if not m:
                sys.exit('dê --endereco (a pasta do candidato não tem o endereço no nome)')
            va = int(m.group(1), 16)
        alvos = [(a.candidato, va)]
    else:
        sys.exit('dê um candidato ou --todos')

    conhecidos = nomes_conhecidos()
    resumo = []
    for caminho, va in alvos:
        achados = auditar(caminho, va, conhecidos)
        niveis = {n for n, _m in achados}
        estado = 'REPROVADO' if 'ERRO' in niveis else 'PRONTO PARA REVISÃO'
        print(f'0x{va:08X}  {estado}  ({caminho})')
        for n, msg in achados:
            print(f'   {n:8s} {msg}')
        resumo.append(estado)
    if len(alvos) > 1:
        print(f"\n{resumo.count('PRONTO PARA REVISÃO')} prontos para revisão, {resumo.count('REPROVADO')} reprovados")
    return 1 if 'REPROVADO' in resumo else 0


if __name__ == '__main__':
    sys.exit(main())
