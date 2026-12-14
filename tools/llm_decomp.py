#!/usr/bin/env python3
"""Decompila funções do jogo com um modelo de linguagem local, em laço com o compilador da Sony.

O modelo (Ollama, llama.cpp ou LM Studio, rodando na própria máquina) propõe C++; o laço compila com o
psp-gcc 1.7.1 (tools/psp_cc.sh, flags do jogo, P-102), compara com o EBOOT original instrução por
instrução e devolve a diferença ao modelo, até casar ou acabarem as tentativas. Nada entra no build por
aqui: o candidato que casa fica em experiments/llm/ e passa pela auditoria (tools/llm_audit.py e a
revisão descrita em docs/LOCAL_LLM.md).

Roda no WSL (ou Linux), a partir de rm3-decomp/, com o Python do venv (rabbitizer e m2c):

    ~/rm3-venv/bin/python tools/llm_decomp.py fila [--max 120] [--min 8] [--n 200] [--folha]
        [--de 0x08804040] [--ate 0x08AB3600] [--sem vfpu,extins] [--sem-blocos 29,101]
    ~/rm3-venv/bin/python tools/llm_decomp.py rodar 0x0880B624 [...] | --fila arq  [--aplicar]
        [--modelo qwen3-coder:30b] [--url http://localhost:11434] [--api ollama|openai]
        [--tentativas 6] [--rodadas 2] [--minutos 30] [--temperatura 0.2] [--ctx 12288] [--refazer]
    ~/rm3-venv/bin/python tools/llm_decomp.py banco [0x0880B5FC ...] [--aplicar] [as opções do rodar]

  fila   lista as funções do jogo que ainda são asm, das menores para as maiores, sem VFPU e sem
         ext/ins (que o GCC 3.3.3 não emite, T-02) e sem os thunks de herança múltipla, que o compilador
         gera sozinho (--com-thunks os inclui). Só leitura: um endereço por linha na saída.
         --sem-blocos pula os blocos do EBOOT_MAP.md (o NN do pacote T-1NN) que outra pessoa reservou:
         o assignee da issue é a trava (WORK_PACKAGES.md).
  rodar  sem --aplicar, mostra o prompt da primeira função e não chama o modelo. Com --aplicar, roda o
         laço e grava experiments/llm/out/<endereço>/ (cada tentativa, melhor.cpp, resultado.json) e uma
         linha em experiments/llm/resultados.csv. Retoma de onde parou: pula a função que esse modelo já
         tentou (--refazer tenta de novo).
  banco  mede o modelo nas funções do jogo que já casaram (progress/decompiled.csv, as de nome func_X),
         tirando dos exemplos do prompt a própria resposta. Com endereços, só essas. Grava em
         experiments/llm/banco/<modelo>/.

Tipos e declarações vêm dos cabeçalhos de decomp/include/ (T-60: um tipo por cabeçalho em
include/unknown/, as funções ainda em asm em include/unknown/functions.h). O candidato é autocontido:
o modelo recebe e devolve tudo no próprio arquivo, e a revisão leva cada coisa para o seu cabeçalho.

A pasta experiments/llm/ fica fora do git: os prompts e as tentativas contêm o asm do jogo.

Comparação: igual à do build, módulo relocação. Nos dois lados, o campo que o linker preenche é
ignorado (`jal`/`j`: os 26 bits do destino; `%hi`/`%lo`: os 16 bits do imediato). O nome que o candidato
dá a cada chamada e global não é conferido aqui: isso é o tools/llm_audit.py.
"""
import argparse
import csv
import datetime
import difflib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.normpath(os.path.join(AQUI, '..'))
DECOMP = os.path.join(RAIZ, 'decomp')
sys.path.insert(0, AQUI)
import elf_obj  # noqa: E402
import unit_map  # noqa: E402
from compare_function import dis  # noqa: E402
from function_features import marcas  # noqa: E402

ELF = os.path.join(RAIZ, 'base', 'EBOOT.elf')
ASM_JOGO = os.path.join(DECOMP, 'asm', 'game')
ASM_ESPERADO = os.path.join(DECOMP, 'build', 'expected', 'asm', 'unknown')
INCLUDE = os.path.join(DECOMP, 'include')
DECOMPILADAS = os.path.join(RAIZ, 'progress', 'decompiled.csv')
SAIDA = os.path.join(RAIZ, 'experiments', 'llm')
PROMPT = os.path.join(AQUI, 'llm_prompt.md')
# as flags do C++ do jogo (P-102, P-108), as mesmas do decomp/configure.py
FLAGS = ['-O2', '-G0', '-fno-exceptions', '-fno-rtti', '-ffunction-sections']

# exemplos do prompt: funções já casadas, de formatos diferentes (cópia de campos, divisão com checagem
# de zero, laço em vetor, chamadas e comparação, float com o escalonador). RESERVA substitui o exemplo
# que for a própria função medida no banco.
EXEMPLOS = [0x088065DC, 0x0883B1F8, 0x08845D28, 0x0881E2D4, 0x08947278]
RESERVA = [0x088386B0, 0x0883DD94, 0x0881B514, 0x0880B5FC]
# fora do banco: o construtor (duas cópias, nome C++) e os inicializadores estáticos com o
# _GLOBAL__I_/_GLOBAL__D_ deles (o fonte não tem func_X: o compilador os gera de um objeto global)
FORA_DO_BANCO = {0x0882C2C4, 0x0882C2EC, 0x0895136C, 0x089513BC, 0x08A98A2C, 0x08A98AF0, 0x08A98B10}

R_MIPS_26, R_MIPS_HI16, R_MIPS_LO16 = 4, 5, 6
RE_NONMATCHING = re.compile(r'^nonmatching (\S+), 0x([0-9A-Fa-f]+)\s*$')
RE_INSTR = re.compile(r'^\s*/\* [0-9A-F]+ ([0-9A-F]{8}) ([0-9A-F]{8}) \*/  (.*)$')
RE_NOME_ASM = re.compile(r'\b((?:func|D|jtbl)_[0-9A-F]{8})\b')


# --------------------------------------------------------------------------- o asm do splat

def arquivo_do_endereco(pasta, va):
    """O .s da pasta com o maior endereço inicial <= va (`blkNN_<endereço>.s` ou `<endereço>.s`)."""
    melhor = None
    for n in os.listdir(pasta):
        m = re.search(r'([0-9A-F]{8})\.s$', n)
        if m and int(m.group(1), 16) <= va and (melhor is None or int(m.group(1), 16) > melhor[0]):
            melhor = (int(m.group(1), 16), n)
    return os.path.join(pasta, melhor[1]) if melhor else None


def funcoes_do_s(caminho):
    """Gera (nome, endereço, bytes, linhas) de cada função de um .s do splat."""
    tam, atual = {}, None
    with open(caminho, encoding='utf-8', errors='replace') as fh:
        for linha in fh:
            linha = linha.rstrip('\n')
            m = RE_NONMATCHING.match(linha)
            if m:
                tam[m.group(1)] = int(m.group(2), 16)
                continue
            if atual is None:
                if linha.startswith('glabel ') and linha.split()[1] in tam:
                    atual = (linha.split()[1], [])
                continue
            if linha.startswith('endlabel ') and linha.split()[1] == atual[0]:
                nome, linhas = atual
                atual = None
                va = next((int(m.group(1), 16) for m in map(RE_INSTR.match, linhas) if m), None)
                if va is not None:
                    yield nome, va, tam[nome], linhas
                continue
            atual[1].append(linha)


_CACHE = {}


def achar_funcao(va, pastas):
    """{nome, va, bytes, linhas, arquivo} da função que começa em va, ou None."""
    for pasta in pastas:
        if not os.path.isdir(pasta):
            continue
        arq = arquivo_do_endereco(pasta, va)
        if not arq:
            continue
        if arq not in _CACHE:
            _CACHE[arq] = {v: {'nome': n, 'va': v, 'bytes': t, 'linhas': ls, 'arquivo': arq}
                           for n, v, t, ls in funcoes_do_s(arq)}
        if va in _CACHE[arq]:
            return _CACHE[arq][va]
    return None


def asm_para_prompt(f):
    """O asm da função sem o comentário de offset/endereço/bytes de cada linha (economiza tokens).
    Devolve (texto, [instrução por instrução, como texto])."""
    out, instrs = [f['nome'] + ':'], []
    for linha in f['linhas']:
        m = RE_INSTR.match(linha)
        if m:
            corpo = m.group(3)
            texto = re.sub(r'\s+', ' ', corpo.strip())
            out.append(('     ' if corpo.startswith(' ') else '    ') + texto)  # 1 espaço a mais: delay slot
            instrs.append(texto)
            continue
        s = linha.strip()
        if s.endswith(':') and s.startswith('.L'):
            out.append(s)
        elif s.split()[:1] in (['jlabel'], ['alabel'], ['dlabel']):
            out.append(s.split()[1] + ':')
    return '\n'.join(out), instrs


MEM_TIPO = {'lw': 'int', 'sw': 'int', 'lh': 'short', 'sh': 'short', 'lhu': 'unsigned short',
            'lb': 'char', 'sb': 'char', 'lbu': 'unsigned char', 'lwc1': 'float', 'swc1': 'float'}
TAM_TIPO = {'int': 4, 'short': 2, 'unsigned short': 2, 'char': 1, 'unsigned char': 1, 'float': 4}
# instruções cujo primeiro operando não é um registrador escrito
SEM_DESTINO = re.compile(r'^(s[bhw]|swc1|sdc1|b\w*|j|jr|jal|jalr|nop|break|syscall|mult\w*|div\w*|'
                         r'madd\w*|msub\w*|mt\w+|c\.\S+|cache|sync)$')
APAGADOS_NA_CHAMADA = {'at', 'v0', 'v1', 'a0', 'a1', 'a2', 'a3'} | {f't{i}' for i in range(10)}


def esqueleto_structs(f, alvo_txt):
    """Os offsets que a função lê e grava através de cada argumento-ponteiro ($a0-$a3), como structs
    prontas, com os campos em ordem e o padding calculado. O modelo pequeno erra essa conta; a ferramenta
    não. Leitura linear (sem seguir os desvios): é uma dica, não uma prova."""
    # registrador -> (argumento que ele ainda guarda, já somado a um índice?)
    mapa = {'a0': (0, False), 'a1': (1, False), 'a2': (2, False), 'a3': (3, False)}
    acessos, apagar = {}, False
    for t in alvo_txt:
        mn, _, resto = t.partition(' ')
        ops = [o.strip() for o in resto.split(',')] if resto else []
        if mn in MEM_TIPO and ops:
            m = re.match(r'^(-?0x[0-9A-Fa-f]+|-?\d+)\(\$(\w+)\)$', ops[-1])
            if m and m.group(2) in mapa and int(m.group(1), 0) >= 0:
                k, indexado = mapa[m.group(2)]
                acessos.setdefault(k, {}).setdefault(int(m.group(1), 0), (MEM_TIPO[mn], indexado))
        if ops and not SEM_DESTINO.match(mn) and ops[0].startswith('$') and not ops[0].startswith('$f'):
            destino, novo = ops[0][1:], None
            if mn == 'move' and len(ops) == 2:
                novo = mapa.get(ops[1][1:])
            elif mn in ('addu', 'or') and len(ops) == 3 and '$zero' in ops[1:]:
                novo = mapa.get((ops[2] if ops[1] == '$zero' else ops[1])[1:])
            elif mn == 'addu' and len(ops) == 3:  # argumento + registrador: acesso a um vetor
                lados = [mapa.get(o[1:]) for o in ops[1:]]
                if sum(x is not None for x in lados) == 1:
                    novo = (next(x for x in lados if x is not None)[0], True)
            if novo is not None:
                mapa[destino] = novo
            else:
                mapa.pop(destino, None)
        if apagar:  # a chamada só acontece depois do delay slot
            for r in APAGADOS_NA_CHAMADA:
                mapa.pop(r, None)
            apagar = False
        if mn in ('jal', 'jalr'):
            apagar = True
    blocos = []
    for k in sorted(acessos):
        nome = f"Unk{f['va']:08X}" + (f'_a{k}' if k else '')
        linhas, cur = [f'struct {nome} {{   /* ${"a%d" % k} */'], 0
        campos = sorted(acessos[k].items())
        for i, (off, (tipo, indexado)) in enumerate(campos):
            if off < cur:  # sobreposto a um campo anterior (union, ou leitura de outra largura)
                continue
            if off > cur:
                linhas.append(f'    char pad{cur:03X}[0x{off - cur:X}];')
            n = 1
            if indexado:  # o tamanho do vetor vai até o próximo campo, se houver
                prox = next((o for o, _x in campos[i + 1:] if o > off), None)
                n = max(1, (prox - off) // TAM_TIPO[tipo]) if prox else 1
                linhas.append(f'    {tipo} m_{off:03X}[{n}];   /* indexed: an array'
                              + ('' if prox else ', length unknown') + ' */')
            else:
                linhas.append(f'    {tipo} m_{off:03X};')
            cur = off + TAM_TIPO[tipo] * n
        blocos.append('\n'.join(linhas + ['};']))
    return '\n'.join(blocos) or None


def float_curto(v, fmt='<f'):
    """O literal C mais curto que volta ao mesmo valor (0.03f, 1.0f, 6.0f)."""
    for p in range(1, 18):
        s = f'{v:.{p}g}'
        if struct.unpack(fmt, struct.pack(fmt, float(s)))[0] == v:
            break
    if not re.search(r'[.einf]', s):
        s += '.0'
    return s + ('f' if fmt == '<f' else '')


def constantes_float(alvo_txt):
    """As constantes float/double que a função carrega do .rodata (`lwc1`/`ldc1` de um `D_`), com o
    valor lido do EBOOT: o modelo não tem como saber o valor só pelo asm."""
    elf = unit_map.Elf(ELF)
    ro = elf.secoes.get('.rodata')
    out = {}
    for t in alvo_txt:
        m = re.match(r'^(lwc1|ldc1) \$f\d+, %lo\((D_([0-9A-F]{8}))\)', t)
        if not m or not ro or not ro[0] <= int(m.group(3), 16) < ro[1]:
            continue
        va = int(m.group(3), 16)
        if m.group(1) == 'lwc1':
            v = struct.unpack('<f', struct.pack('<I', elf.u32(va)))[0]
            out[m.group(2)] = float_curto(v)
        else:
            v = struct.unpack('<d', struct.pack('<II', elf.u32(va), elf.u32(va + 4)))[0]
            out[m.group(2)] = float_curto(v, '<d') + ' (double)'
    return out


def m2c_rascunho(f):
    """O rascunho do m2c (C com tipos chutados), ou None. Só como dica para o modelo."""
    m2c = os.path.join(os.path.dirname(sys.executable), 'm2c')
    if not os.path.exists(m2c):
        m2c = shutil.which('m2c')
    if not m2c:
        return None
    with tempfile.TemporaryDirectory() as tmp:
        s = os.path.join(tmp, 'f.s')
        with open(s, 'w', encoding='utf-8') as fh:
            fh.write('.set noat\n.set noreorder\n.section .text\n\n')
            fh.write(f"glabel {f['nome']}\n" + '\n'.join(f['linhas']) + f"\nendlabel {f['nome']}\n")
        try:
            r = subprocess.run([m2c, '--target', 'mipsel-gcc-c', s], capture_output=True, text=True,
                               timeout=60)
        except (subprocess.TimeoutExpired, OSError):
            return None
    texto = r.stdout.strip()
    if r.returncode != 0 or not texto:
        return None
    linhas = texto.splitlines()
    return '\n'.join(linhas[:80] + (['/* ... */'] if len(linhas) > 80 else []))


# --------------------------------------------------------------------------- os exemplos e os cabeçalhos

RE_TIPO = re.compile(r'^(struct|class|union) (\w+)\b[^;()]*\{.*?^\};', re.S | re.M)
RE_INCLUI = re.compile(r'^\s*#\s*include\s+"([^"]+)"', re.M)


def cabecalhos():
    """Os cabeçalhos que o include/unknown.h puxa, em profundidade: cada um depois dos que ele inclui,
    então um tipo vem sempre depois dos tipos de que depende. [(caminho relativo a include/, texto)]."""
    vistos, ordem = set(), []

    def visitar(rel):
        if rel in vistos:
            return
        vistos.add(rel)
        caminho = os.path.join(INCLUDE, rel)
        if not os.path.exists(caminho):
            return
        txt = open(caminho, encoding='utf-8').read()
        for inc in RE_INCLUI.findall(txt):
            visitar(inc)
        ordem.append((rel, txt))
    visitar('unknown.h')
    return ordem


def ler_includes():
    """Os tipos e as declarações dos cabeçalhos (T-60): ([(nome, palavra-chave, texto)],
    [(nome, declaração)]). Os tipos vêm sem as linhas RM3_OFFSET/RM3_SIZE, que não emitem nada e
    precisam do rm3_types.h; as declarações, dos blocos `extern "C" {` (include/unknown/functions.h)."""
    tipos, decls = [], []
    for _rel, txt in cabecalhos():
        sem_coment = re.sub(r'/\*.*?\*/', '', txt, flags=re.S)
        for m in RE_TIPO.finditer(txt):
            tipos.append((m.group(2), m.group(1), m.group(0)))
        for bloco in re.findall(r'^extern "C" \{\n(.*?)^\}', sem_coment, re.S | re.M):
            for linha in bloco.splitlines():
                linha = linha.strip()
                m = re.match(r'(?:extern\s+)?[\w\s*&:<>,]+?\b(\w+)\s*[(;\[]', linha)
                if m:
                    corpo = re.sub(r'^extern\s+', '', linha)
                    decls.append((m.group(1), 'extern "C" ' + corpo))
    return tipos, decls


def contexto_de(nomes, tipos, decls):
    """Do que esses nomes precisam (fecho sobre tipos e declarações): (declarações adiantadas dos tipos,
    tipos, declarações), cada lista na ordem dos cabeçalhos. As declarações de função vêm antes das
    definições dos tipos, porque um método inline pode chamar uma delas; as adiantadas deixam a
    assinatura usar um tipo definido depois."""
    usados_t, usados_d = set(), set()
    pend = set(nomes)
    while pend:
        n = pend.pop()
        for nome, _k, texto in tipos:
            if nome == n and nome not in usados_t:
                usados_t.add(nome)
                pend |= set(re.findall(r'\b\w+\b', texto)) - {nome}
        for nome, texto in decls:
            if nome == n and nome not in usados_d:
                usados_d.add(nome)
                pend |= set(re.findall(r'\b\w+\b', texto)) - {nome}
    t = [(n, k, x) for n, k, x in tipos if n in usados_t]
    d = [x for n, x in decls if n in usados_d]
    adiantadas = [f'{k} {n};' for n, k, _x in t] if d else []
    return adiantadas, [x for _n, _k, x in t], d


def contexto_em_texto(adiantadas, t, d):
    """O contexto como blocos de código, na ordem em que compilam."""
    return ([('\n'.join(adiantadas))] if adiantadas else []) + (['\n'.join(d)] if d else []) + t


def decompiladas():
    """{endereço: arquivo} de progress/decompiled.csv."""
    with open(DECOMPILADAS, encoding='utf-8') as fh:
        return {int(r['vaddr'], 16): r['arquivo'] for r in csv.DictReader(fh)}


def msg_alvo(f, asm_txt, conhecidas, rascunho):
    n = f['bytes'] // 4
    partes = [f"Decompile {f['nome']} ({f['bytes']} bytes, {n} instructions).\n```asm\n{asm_txt}\n```"]
    instrs = asm_para_prompt(f)[1]
    cst = constantes_float(instrs)
    if cst:
        partes.append('Float constants it loads from .rodata, with their values. Write each one as the '
                      'literal, not as a variable:\n' +
                      '\n'.join(f'- `{n}` = `{v}`' for n, v in cst.items()))
    esq = esqueleto_structs(f, instrs)
    if esq:
        partes.append('The offsets it reads and writes through each pointer argument, as a ready layout '
                      '(fields in offset order, padding already computed). Start from it: rename the '
                      'fields, turn a run of fields into an array or a nested struct when the code copies '
                      'them as a block, and keep every offset where it is:\n```cpp\n' + esq + '\n```')
    if conhecidas:
        partes.append('Known declarations of names it uses (copy them as they are):\n```cpp\n'
                      + '\n\n'.join(conhecidas) + '\n```')
    if rascunho:
        partes.append('A draft from the m2c decompiler, for reference only: its types are guesses (`?` '
                      'means unknown) and it does not match:\n```c\n' + rascunho + '\n```')
    return '\n\n'.join(partes)


def fonte_autocontida(arquivo, tipos, decls):
    """Um fonte de decomp/src/ com os tipos e declarações dos cabeçalhos que ele usa escritos no próprio
    arquivo, no lugar do #include: é a forma que o modelo deve devolver."""
    fonte = open(os.path.join(RAIZ, arquivo), encoding='utf-8').read()
    linhas = [x for x in fonte.splitlines() if not x.startswith('#include')]
    cab = []
    while linhas and linhas[0].startswith('//'):
        cab.append(linhas.pop(0))
    corpo = '\n'.join(linhas).strip()
    ctx = contexto_em_texto(*contexto_de(set(re.findall(r'\b\w+\b', corpo)), tipos, decls))
    texto = '\n'.join(cab) + '\n\n' + '\n\n'.join(ctx + [corpo])
    return texto.strip() + '\n'


def exemplos_do_prompt(excluir, tipos, decls):
    """Pares (usuário, assistente) com funções já casadas: o asm original e o fonte que casa."""
    dec = decompiladas()
    escolhidos = [va for va in EXEMPLOS if dec.get(va) != excluir]
    escolhidos += [va for va in RESERVA if dec.get(va) != excluir][:len(EXEMPLOS) - len(escolhidos)]
    msgs = []
    for va in escolhidos:
        f = achar_funcao(va, (ASM_ESPERADO,))
        if f is None or va not in dec:
            continue
        asm_txt, _ = asm_para_prompt(f)
        msgs.append({'role': 'user', 'content': msg_alvo(f, asm_txt, None, None)})
        msgs.append({'role': 'assistant',
                     'content': '```cpp\n' + fonte_autocontida(dec[va], tipos, decls) + '```'})
    return msgs


# --------------------------------------------------------------------------- compilar e comparar

def compilar(fonte, va, tmp, constantes=False):
    """Compila o candidato num diretório do Linux. Devolve (caminho do .o ou None, mensagens)."""
    src, obj = os.path.join(tmp, 'cand.cpp'), os.path.join(tmp, 'cand.o')
    if os.path.exists(obj):
        os.remove(obj)
    with open(src, 'w', encoding='utf-8') as fh:
        fh.write(fonte)
    cmd = ['bash', os.path.join(AQUI, 'psp_cc.sh'), '--nome', 'cand.cpp']
    if constantes:  # as constantes float passam a ser as do original (tools/elf_cst_abs.py)
        cmd += ['--inicio', f'0x{va:08X}']
    cmd += [obj, src] + FLAGS
    # cwd sem include/: o candidato é autocontido, e um tipo do unknown.h não colide com o dele
    r = subprocess.run(cmd, cwd=tmp, capture_output=True, text=True, timeout=180)
    msg = (r.stderr + r.stdout).strip()
    if r.returncode != 0 or not os.path.exists(obj):
        return None, msg[-3000:]
    return obj, msg


def secao_da_funcao(o, nome):
    """(símbolo, seção) da função `nome` no objeto, e a lista das funções de código que ele define.
    Com -ffunction-sections (P-108) cada função está na sua `.text.<nome>`; uma cópia COMDAT, em
    `.gnu.linkonce.t.<nome>`."""
    codigo = {s['i'] for s in o.secoes if elf_obj.eh_codigo(s['nome']) and s['tam']}
    funcs = [s for s in o.simbolos if s['tipo'] == 2 and s['secao'] in codigo and s['tam']]
    simb = next((s for s in funcs if s['nome'] == nome), None)
    return simb, (o.secoes[simb['secao']] if simb else None), funcs


def ler_candidato(obj, nome):
    """Palavras e relocações da função `nome` do objeto, e o que mais o objeto tem."""
    o = elf_obj.Objeto(obj)
    simb, texto, funcs = secao_da_funcao(o, nome)
    if simb is None:
        return {'erro': 'sem_funcao', 'funcs': [s['nome'] for s in funcs]}
    ini, n = simb['valor'], simb['tam']
    pal = [int.from_bytes(texto['dados'][ini + 4 * i:ini + 4 * i + 4], 'little') for i in range(n // 4)]
    rel = {}
    for off, tipo, k in o.relocs.get(texto['i'], []):
        if ini <= off < ini + n:
            s = o.simbolos[k]
            nome_s = s['nome'] or (o.secoes[s['secao']]['nome'] if 0 < s['secao'] < len(o.secoes) else '?')
            rel[(off - ini) // 4] = (tipo, nome_s)
    outros = [s['nome'] for s in funcs if s is not simb]
    dados = [(nm, t) for nm, t in o.alocadas() if not elf_obj.eh_codigo(nm)]
    return {'palavras': pal, 'rel': rel, 'outros': outros, 'tam_texto': texto['tam'], 'dados': dados}


def chave(w, relocado):
    """A instrução sem o campo que o linker preenche."""
    if w >> 26 in (2, 3):  # j, jal
        return w & 0xFC000000
    return w & 0xFFFF0000 if relocado else w


def texto_cand(w, va, rel):
    t = re.sub(r'\s+', ' ', dis(w, va).strip())
    if rel is None:
        return t
    tipo, simb = rel
    if tipo == R_MIPS_26:
        return re.sub(r'\S+$', simb, t)
    if tipo == R_MIPS_HI16:
        return re.sub(r'[-\w]+$', f'%hi({simb})', t)
    if tipo == R_MIPS_LO16:
        if re.search(r'\(\$\w+\)$', t):
            return re.sub(r'[-\w]+(\(\$\w+\))$', rf'%lo({simb})\1', t)
        return re.sub(r'[-\w]+$', f'%lo({simb})', t)
    return t


def comparar(f, alvo, alvo_txt, cand):
    """(número de diferenças, igual?, tabela lado a lado). Diferenças contadas pelo alinhamento."""
    reloc_alvo = ['%hi(' in t or '%lo(' in t or '%gp_rel(' in t for t in alvo_txt]
    ka = [chave(w, r) for w, r in zip(alvo, reloc_alvo)]
    pc = cand['palavras']
    kc = [chave(w, i in cand['rel'] and cand['rel'][i][0] in (R_MIPS_HI16, R_MIPS_LO16))
          for i, w in enumerate(pc)]
    linhas, difs = [], 0
    sm = difflib.SequenceMatcher(None, ka, kc, autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag != 'equal':
            difs += max(i2 - i1, j2 - j1)
        for k in range(max(i2 - i1, j2 - j1)):
            i = i1 + k if i1 + k < i2 else None
            j = j1 + k if j1 + k < j2 else None
            marca = '  ' if tag == 'equal' else ('! ' if i is not None and j is not None
                                                 else ('- ' if j is None else '+ '))
            ta = alvo_txt[i] if i is not None else ''
            tc = texto_cand(pc[j], f['va'] + 4 * j, cand['rel'].get(j)) if j is not None else ''
            linhas.append((marca, ta, tc))
    igual = difs == 0 and len(ka) == len(kc)
    if len(linhas) > 80:  # função longa: só as diferenças, com 3 linhas de contexto
        perto = {i for k, x in enumerate(linhas) if x[0] != '  ' for i in range(k - 3, k + 4)}
        enxuto, pulou = [], False
        for k, x in enumerate(linhas):
            if k in perto:
                enxuto.append(x)
                pulou = False
            elif not pulou:
                enxuto.append(('  ', '...', '...'))
                pulou = True
        linhas = enxuto
    larg = max([len(x[1]) for x in linhas] + [6])
    tabela = '\n'.join([f"  {'TARGET':{larg}} | YOURS"] + [f'{m}{a:{larg}} | {c}' for m, a, c in linhas])
    return difs, igual, tabela


def avaliar(fonte, f, alvo, alvo_txt, tmp):
    """Compila e compara um candidato. Devolve {compilou, igual, difs, feedback}."""
    n = len(alvo)
    obj, msg = compilar(fonte, f['va'], tmp)
    if obj is None:
        return {'compilou': False, 'igual': False, 'difs': None,
                'feedback': f'It did not compile:\n```\n{msg}\n```\nSend the complete corrected file.'}
    cand = ler_candidato(obj, f['nome'])
    if cand is None or 'erro' in cand:
        tem = ', '.join(cand['funcs']) if cand else 'nothing'
        return {'compilou': True, 'igual': False, 'difs': None,
                'feedback': f"The object has no function named {f['nome']} (it has: {tem}). Define it "
                            f"with C linkage: `extern \"C\" ... {f['nome']}(...)`."}
    difs, igual, tabela = comparar(f, alvo, alvo_txt, cand)
    notas = []
    if cand['outros']:
        notas.append('Your file also emits other functions (' + ', '.join(cand['outros']) +
                     '); the target file has only this one. Make helpers `extern`, not `static`/inline.')
        igual = False
    if igual:  # confere as constantes float com as do original
        obj2, msg2 = compilar(fonte, f['va'], tmp, constantes=True)
        if obj2 is None:
            igual = False
            notas.append('The instructions match, but a float constant is not the one the original '
                         f'uses:\n```\n{msg2}\n```')
    if igual:
        return {'compilou': True, 'igual': True, 'difs': 0, 'feedback': 'IDENTICAL.'}
    cab = (f"{difs} differences (target {n} instructions, yours {len(cand['palavras'])}).")
    return {'compilou': True, 'igual': False, 'difs': max(difs, 1),
            'feedback': cab + '\n```\n' + tabela + '\n```\n' + '\n'.join(notas) +
                        ('\n' if notas else '') + 'Fix the code and send the complete file again.'}


# --------------------------------------------------------------------------- o modelo

def perguntar(a, msgs, temperatura):
    """Uma resposta do modelo: (texto, {tokens e tempos})."""
    if a.api == 'ollama':
        url = a.url.rstrip('/') + '/api/chat'
        # keep_alive curto: acabada a fila, o modelo sai da memória e o WSL devolve a RAM ao Windows
        corpo = {'model': a.modelo, 'messages': msgs, 'stream': False, 'keep_alive': '10m',
                 'options': {'temperature': temperatura, 'num_ctx': a.ctx, 'num_predict': a.max_tokens}}
        if a.threads:  # na CPU híbrida (núcleos P e E), só os P costuma ser mais rápido
            corpo['options']['num_thread'] = a.threads
    else:  # OpenAI-compatível: llama.cpp (llama-server), LM Studio, vLLM
        url = a.url.rstrip('/') + '/v1/chat/completions'
        corpo = {'model': a.modelo, 'messages': msgs, 'temperature': temperatura,
                 'max_tokens': a.max_tokens}
    req = urllib.request.Request(url, data=json.dumps(corpo).encode(),
                                 headers={'Content-Type': 'application/json'})
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=a.timeout) as r:
            resp = json.load(r)
    except urllib.error.HTTPError as e:
        corpo_erro = e.read().decode(errors='replace')
        sys.exit(f'o servidor do modelo recusou ({e.code}): {corpo_erro}\n'
                 f'(modelo não baixado? no WSL: ollama pull {a.modelo})')
    except urllib.error.URLError as e:
        sys.exit(f'sem resposta de {url}: {e.reason}\n(o Ollama está rodando? no WSL: ollama serve)')
    if a.api == 'ollama':
        texto = resp['message']['content']
        info = {'tokens_prompt': resp.get('prompt_eval_count', 0), 'tokens_resposta': resp.get('eval_count', 0)}
        for k, n, d in (('tok_s_prompt', 'prompt_eval_count', 'prompt_eval_duration'),
                        ('tok_s_resposta', 'eval_count', 'eval_duration')):
            if resp.get(d):
                info[k] = round(resp.get(n, 0) / (resp[d] / 1e9), 1)
    else:
        texto = resp['choices'][0]['message']['content']
        u = resp.get('usage', {})
        info = {'tokens_prompt': u.get('prompt_tokens', 0), 'tokens_resposta': u.get('completion_tokens', 0)}
    info['segundos'] = round(time.time() - t0, 1)
    return re.sub(r'<think>.*?</think>', '', texto, flags=re.S), info


def extrair_codigo(texto):
    blocos = re.findall(r'```[ \t]*(?:cpp|c\+\+|cc|c)?[ \t]*\n(.*?)```', texto, re.S)
    return blocos[-1].strip() + '\n' if blocos else None


# --------------------------------------------------------------------------- o laço

def preparar(f, excluir=None):
    """As mensagens iniciais para a função: regras, exemplos e o pedido."""
    tipos, decls = ler_includes()
    asm_txt, _ = asm_para_prompt(f)
    nomes = set(RE_NOME_ASM.findall(asm_txt))
    # no banco, nada dos cabeçalhos: eles entregariam os tipos da resposta
    conhecidas = contexto_em_texto(*contexto_de(nomes, tipos, decls)) if excluir is None else []
    msgs = [{'role': 'system', 'content': open(PROMPT, encoding='utf-8').read()}]
    msgs += exemplos_do_prompt(excluir, tipos, decls)
    msgs.append({'role': 'user', 'content': msg_alvo(f, asm_txt, conhecidas, m2c_rascunho(f))})
    return msgs


def decompilar(a, f, pasta, excluir=None):
    """O laço numa função. Grava as tentativas em `pasta` e devolve o resultado."""
    os.makedirs(pasta, exist_ok=True)
    elf = unit_map.Elf(ELF)
    alvo = list(elf.palavras(f['va'], f['bytes'] // 4))
    _asm, alvo_txt = asm_para_prompt(f)
    if len(alvo_txt) != len(alvo):
        sys.exit(f"{f['nome']}: o asm tem {len(alvo_txt)} instruções e o EBOOT {len(alvo)}")
    base = preparar(f, excluir)
    with open(os.path.join(pasta, 'prompt.txt'), 'w', encoding='utf-8') as fh:
        fh.write('\n\n'.join(f"===== {m['role']}\n{m['content']}" for m in base))
    melhor, tentativa, t0, tokens = None, 0, time.time(), 0
    vistas = {}  # código normalizado -> primeira tentativa que o mandou
    with tempfile.TemporaryDirectory(prefix='rm3llm_') as tmp:
        for rodada in range(a.rodadas):
            msgs = [dict(m) for m in base]
            if melhor:  # rodada nova: conversa limpa, partindo do melhor candidato até aqui
                msgs[-1]['content'] += ('\n\nThe best attempt so far, and how it compares:\n```cpp\n'
                                        + melhor['fonte'] + '```\n' + melhor['feedback'])
            temperatura = a.temperatura + 0.3 * rodada
            for _ in range(a.tentativas):
                if time.time() - t0 > a.minutos * 60:
                    break
                tentativa += 1
                resposta, info = perguntar(a, msgs, temperatura)
                tokens += info['tokens_prompt'] + info['tokens_resposta']
                fonte = extrair_codigo(resposta)
                if fonte is None:
                    res = {'compilou': False, 'igual': False, 'difs': None,
                           'feedback': 'No ```cpp code block found. Answer with one ```cpp block '
                                       'holding the complete file.'}
                else:
                    res = avaliar(fonte, f, alvo, alvo_txt, tmp)
                    with open(os.path.join(pasta, f't{tentativa:02d}.cpp'), 'w', encoding='utf-8') as fh:
                        fh.write(fonte)
                    # o modelo pequeno às vezes devolve o mesmo código: dizer isso a ele com todas as letras
                    norma = re.sub(r'\s+', '', re.sub(r'//[^\n]*|/\*.*?\*/', '', fonte, flags=re.S))
                    if norma in vistas and not res['igual']:
                        res['feedback'] = (f'This is the same code as attempt {vistas[norma]}, so it gives '
                                           'the same result. Write it differently.\n' + res['feedback'])
                    vistas.setdefault(norma, tentativa)
                with open(os.path.join(pasta, f't{tentativa:02d}.txt'), 'w', encoding='utf-8') as fh:
                    fh.write(f'rodada {rodada + 1}, temperatura {temperatura:.1f}, {info}\n\n'
                             f'===== resposta\n{resposta}\n\n===== retorno\n{res["feedback"]}\n')
                estado = 'IGUAL' if res['igual'] else (f"{res['difs']} dif" if res['difs'] else
                                                         ('não compilou' if fonte else 'sem código'))
                print(f"  t{tentativa:02d}  {estado:14s} {info['segundos']:6.0f} s  "
                      f"{info['tokens_prompt']}+{info['tokens_resposta']} tokens"
                      + (f" ({info.get('tok_s_prompt')}/{info.get('tok_s_resposta')} tok/s)"
                         if 'tok_s_resposta' in info else ''), flush=True)
                if fonte and res['difs'] is not None and (melhor is None or res['difs'] < melhor['difs']):
                    melhor = {'difs': res['difs'], 'fonte': fonte, 'feedback': res['feedback']}
                if res['igual']:
                    break
                msgs.append({'role': 'assistant', 'content': resposta})
                msgs.append({'role': 'user', 'content': f'Attempt {tentativa}: ' + res['feedback']})
            if melhor and melhor['difs'] == 0:
                break
            if time.time() - t0 > a.minutos * 60:
                break
    if melhor:
        with open(os.path.join(pasta, 'melhor.cpp'), 'w', encoding='utf-8') as fh:
            fh.write(melhor['fonte'])
    resultado = {'endereco': f"0x{f['va']:08X}", 'nome': f['nome'], 'bytes': f['bytes'],
                 'modelo': a.modelo, 'status': 'IGUAL' if melhor and melhor['difs'] == 0 else 'DIFERENTE',
                 'difs': melhor['difs'] if melhor else '', 'tentativas': tentativa,
                 'segundos': round(time.time() - t0), 'tokens': tokens,
                 'data': datetime.datetime.now().isoformat(timespec='seconds')}
    with open(os.path.join(pasta, 'resultado.json'), 'w', encoding='utf-8') as fh:
        json.dump(resultado, fh, indent=1, ensure_ascii=False)
    return resultado


CAMPOS = ['endereco', 'nome', 'bytes', 'modelo', 'status', 'difs', 'tentativas', 'segundos', 'tokens', 'data']


def anexar(caminho, resultado):
    novo = not os.path.exists(caminho)
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    with open(caminho, 'a', encoding='utf-8', newline='') as fh:
        w = csv.DictWriter(fh, CAMPOS)
        if novo:
            w.writeheader()
        w.writerow(resultado)


def ja_tentadas(caminho, modelo):
    if not os.path.exists(caminho):
        return {}
    with open(caminho, encoding='utf-8') as fh:
        return {r['endereco']: r['status'] for r in csv.DictReader(fh) if r['modelo'] == modelo}


# --------------------------------------------------------------------------- comandos

def eh_thunk(palavras):
    """Um thunk não virtual de herança múltipla (P-NOVO, docs/FINDINGS.md): o GCC 3.3 o emite como
    função comum, que chama o método com o `this` diminuído do deslocamento da base:
    addiu $sp,-0x10 / sw $ra / jal <método> / addiu $a0,$a0,-N / lw $ra / jr $ra / addiu $sp,0x10.
    Não é código do fonte: sai sozinho quando a classe é reconstruída, por isso a fila o deixa de fora."""
    w = list(palavras)
    return (len(w) == 7 and w[0] == 0x27BDFFF0 and w[1] == 0xAFBF0000 and w[2] >> 26 == 3
            and w[3] >> 16 == 0x2484 and w[3] & 0x8000 and w[4] == 0x8FBF0000
            and w[5] == 0x03E00008 and w[6] == 0x27BD0010)


def cmd_fila(a):
    elf = unit_map.Elf(ELF)
    sem = set(filter(None, a.sem.split(',')))
    dec = decompiladas()
    pular = {int(x) for x in a.sem_blocos.split(',') if x.strip()} if a.sem_blocos else set()
    achadas = []
    for n in sorted(os.listdir(ASM_JOGO)):
        if not n.endswith('.s'):
            continue
        m = re.match(r'blk(\d+)_', n)  # game/blkNN_<endereço>.s: o bloco NN do EBOOT_MAP.md
        if m and int(m.group(1)) in pular:
            continue
        for _nome, va, tam, _l in funcoes_do_s(os.path.join(ASM_JOGO, n)):
            if not (a.min <= tam <= a.max and a.de <= va < a.ate) or va in dec:
                continue
            pal = list(elf.palavras(va, tam // 4))
            m = marcas(pal)
            if m & sem or (a.folha and 'call' in m) or (not a.com_thunks and eh_thunk(pal)):
                continue
            achadas.append((tam, va, m))
    achadas.sort()
    for tam, va, m in achadas[:a.n]:
        print(f"0x{va:08X} {tam} {','.join(sorted(m)) or '-'}")
    print(f'{len(achadas)} funções passaram pelos filtros; listadas {min(a.n, len(achadas))}',
          file=sys.stderr)


def enderecos(a):
    vas = [int(x, 0) for x in a.enderecos]
    if a.fila:
        with open(a.fila, encoding='utf-8') as fh:
            vas += [int(x.split()[0], 0) for x in fh if x.strip() and not x.startswith('#')]
    return vas


def mostrar_prompt(msgs):
    total = sum(len(m['content']) for m in msgs)
    for m in msgs:
        print(f"===== {m['role']}\n{m['content']}\n")
    print(f'(sem --aplicar: o modelo não foi chamado. {len(msgs)} mensagens, {total} caracteres, '
          f'~{total // 3} tokens)')


def cmd_rodar(a):
    vas = enderecos(a)
    if not vas:
        sys.exit('nenhum endereço: dê endereços ou --fila')
    dec = decompiladas()
    feitas = ja_tentadas(os.path.join(SAIDA, 'resultados.csv'), a.modelo)
    if not a.aplicar:
        f = achar_funcao(vas[0], (ASM_JOGO,))
        if f is None:
            sys.exit(f'0x{vas[0]:08X}: não é o começo de uma função em decomp/asm/game/')
        mostrar_prompt(preparar(f))
        return
    iguais = 0
    for k, va in enumerate(vas, 1):
        chave_ = f'0x{va:08X}'
        if va in dec:
            print(f'{chave_}: já está no build (progress/decompiled.csv), pulando')
            continue
        if chave_ in feitas and not a.refazer:
            print(f'{chave_}: já tentada com {a.modelo} ({feitas[chave_]}), pulando (--refazer tenta de novo)')
            continue
        f = achar_funcao(va, (ASM_JOGO,))
        if f is None:
            print(f'{chave_}: não é o começo de uma função em decomp/asm/game/, pulando')
            continue
        print(f"[{k}/{len(vas)}] {f['nome']} ({f['bytes']} B)", flush=True)
        r = decompilar(a, f, os.path.join(SAIDA, 'out', chave_[2:]))
        anexar(os.path.join(SAIDA, 'resultados.csv'), r)
        iguais += r['status'] == 'IGUAL'
        print(f"  => {r['status']} {r['difs']}  ({r['tentativas']} tentativas, {r['segundos']} s)", flush=True)
    print(f'{iguais} IGUAL nesta execução. Próximo passo: ~/rm3-venv/bin/python tools/llm_audit.py --todos')


def cmd_banco(a):
    dec = decompiladas()
    vas = sorted(va for va, arq in dec.items()
                 if arq.startswith('decomp/src/unknown/') and va not in FORA_DO_BANCO)
    # só as de nome func_X: um membro C++ (nome com mangling) não é o que o laço pede ao modelo
    vas = [va for va in vas if (achar_funcao(va, (ASM_ESPERADO,)) or {}).get('nome', '').startswith('func_')]
    if a.enderecos:
        pedidas = {int(x, 0) for x in a.enderecos}
        vas = [va for va in vas if va in pedidas]
    pasta = os.path.join(SAIDA, 'banco', re.sub(r'[^\w.-]', '_', a.modelo) + (f'_{a.rotulo}' if a.rotulo else ''))
    if not a.aplicar:
        f = achar_funcao(vas[0], (ASM_ESPERADO,))
        mostrar_prompt(preparar(f, excluir=dec[vas[0]]))
        print(f'banco: {len(vas)} funções: ' + ' '.join(f'0x{v:08X}' for v in vas))
        return
    res = []
    for k, va in enumerate(vas, 1):
        f = achar_funcao(va, (ASM_ESPERADO,))
        if f is None:
            print(f'0x{va:08X}: sem asm em decomp/build/expected/ (rode python3 decomp/configure.py)')
            continue
        print(f"[{k}/{len(vas)}] {f['nome']} ({f['bytes']} B)", flush=True)
        r = decompilar(a, f, os.path.join(pasta, f'{va:08X}'), excluir=dec[va])
        anexar(os.path.join(pasta, 'resumo.csv'), r)
        res.append(r)
        print(f"  => {r['status']} {r['difs']}  ({r['tentativas']} tentativas, {r['segundos']} s)", flush=True)
    iguais = sum(r['status'] == 'IGUAL' for r in res)
    seg = sum(r['segundos'] for r in res)
    print(f'banco {a.modelo}: {iguais} de {len(res)} IGUAL, {seg // 60} min no total')


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest='cmd', required=True)
    f = sub.add_parser('fila', help='lista funções candidatas')
    f.add_argument('--min', type=int, default=8)
    f.add_argument('--max', type=int, default=120)
    f.add_argument('--n', type=int, default=200)
    f.add_argument('--de', type=lambda x: int(x, 0), default=0x08804040)
    f.add_argument('--ate', type=lambda x: int(x, 0), default=0x08AB3600)
    f.add_argument('--sem', default='vfpu,extins', help='marcas do function_features.py a excluir')
    f.add_argument('--folha', action='store_true', help='só funções que não chamam outras')
    f.add_argument('--com-thunks', action='store_true',
                   help='inclui os thunks de herança múltipla (o compilador os gera: P-NOVO)')
    f.add_argument('--sem-blocos', help='blocos do EBOOT_MAP.md a pular (o NN do pacote T-1NN), '
                                        'por exemplo os reservados por outra pessoa: 29,101')
    for nome in ('rodar', 'banco'):
        p = sub.add_parser(nome)
        p.add_argument('enderecos', nargs='*')
        if nome == 'rodar':
            p.add_argument('--fila', help='arquivo com um endereço por linha (saída do comando fila)')
            p.add_argument('--refazer', action='store_true')
        else:
            p.add_argument('--rotulo', help='sufixo da pasta do banco, para comparar versões do prompt')
        p.add_argument('--aplicar', action='store_true', help='chama o modelo e grava os resultados')
        p.add_argument('--modelo', default='qwen3-coder:30b')
        p.add_argument('--url', default='http://localhost:11434')
        p.add_argument('--api', choices=('ollama', 'openai'), default='ollama')
        p.add_argument('--tentativas', type=int, default=6, help='por rodada')
        p.add_argument('--rodadas', type=int, default=2, help='conversas novas a partir do melhor')
        p.add_argument('--minutos', type=float, default=30, help='teto de tempo por função')
        p.add_argument('--temperatura', type=float, default=0.2)
        # 12k cabem o prompt (~3k) e 6 tentativas; cada token a mais custa RAM (cache KV) na CPU
        p.add_argument('--ctx', type=int, default=12288, help='janela de contexto (num_ctx do Ollama)')
        p.add_argument('--max-tokens', type=int, default=2048, help='teto da resposta')
        p.add_argument('--timeout', type=int, default=1800, help='segundos por resposta')
        p.add_argument('--threads', type=int, help='threads da CPU para o modelo (Ollama: num_thread)')
    a = ap.parse_args()
    {'fila': cmd_fila, 'rodar': cmd_rodar, 'banco': cmd_banco}[a.cmd](a)


if __name__ == '__main__':
    main()
