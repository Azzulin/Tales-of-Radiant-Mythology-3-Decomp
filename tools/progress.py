#!/usr/bin/env python3
"""Mede o progresso da decompilação e atualiza README, badges e histórico.

Lê só arquivos versionados (nenhum dado do jogo), então roda igual na máquina de quem contribui e no
GitHub Actions:
  symbols/ghidra_functions.csv   lista de funções exportada do Ghidra (endereço, tamanho, nome)
  symbols/eboot.csv            rótulos e a fonte de cada um (tools/eboot_labels.py)
  experiments/compiler/results/*.csv   casamentos byte a byte com bibliotecas
  progress/decompiled.csv    (opcional) funções do jogo decompiladas e casadas: vaddr,bytes,arquivo
  ACTION_PLAN.md              as caixas [x] / [~] / [ ] de cada fase

Gera:
  progress/progress.json      os números
  progress/*.svg               badges (gerados aqui, sem depender de serviço externo)
  README.md                     a seção entre <!-- PROGRESS:START --> e <!-- PROGRESS:END -->

    py -X utf8 tools/progress.py               # regenera tudo
    py -X utf8 tools/progress.py --registrar   # e acrescenta uma linha datada ao histórico
    py -X utf8 tools/progress.py --verificar   # só confere (CI): sai 1 se algo estiver desatualizado
"""
import argparse
import csv
import datetime
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from eboot_labels import casamentos  # noqa: E402

RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
PROG = os.path.join(RAIZ, 'progress')

# .text do EBOOT limpo (P-41, SURVEY §2) e as regiões medidas (SURVEY §2.4)
TEXT_DE, TEXT_TAM = 0x08804040, 3258372
TEXT_ATE = TEXT_DE + TEXT_TAM
REGIOES = [
    ('Game code', 0x08804040, 0x08AB0000),
    ('LibTomCrypt / TomsFastMath', 0x08AB0000, 0x08ACC368),
    ('C++ runtime (libstdc++/libsupc++)', 0x08ACC368, 0x08AF85F0),
    ('C library (newlib) + libgcc', 0x08AF85F0, TEXT_ATE),
]
# módulos de batalha: medidos no P-98 (ainda não importados)
PRX_TEXT, PRX_FUNCOES, PRX_N = 6907136, 30045, 153
LIBS_SDK = {'libc', 'libm', 'libstdc++', 'libsupc++', 'libgcc'}
PROVISORIO = re.compile(r'^(FUN_|alfa_|prx_|libc_[0-9A-F]{8}$|thunk_|LAB_)')
CAIXA = re.compile(r'^- \[( |x|~)\]')
FASE = re.compile(r'^### Fase (\d+) — (.+)$')
INICIO, FIM = '<!-- PROGRESS:START -->', '<!-- PROGRESS:END -->'
# títulos das fases no README (inglês); a fonte das caixas continua sendo o ACTION_PLAN.md
TITULOS = {0: 'Foundation', 1: 'Binary map (Ghidra, compiler ID)', 2: 'Build skeleton (byte-identical asm build)',
           3: 'Function-by-function decompilation', 4: 'Port / mods', 5: 'Translation'}


def ler_csv(caminho):
    if not os.path.exists(caminho):
        return []
    with open(caminho, encoding='utf-8') as fh:
        return list(csv.DictReader(fh))


def medir():
    funcs = []
    for r in ler_csv(os.path.join(RAIZ, 'symbols', 'ghidra_functions.csv')):
        va = int(r['vaddr'], 16)
        if TEXT_DE <= va < TEXT_ATE:
            funcs.append((va, min(int(r['ate_proxima']), TEXT_ATE - va), r['nome']))
    res = os.path.join(RAIZ, 'experiments', 'compiler', 'results')
    casadas = casamentos([os.path.join(res, 'libs_1.7.1_*.csv'),
                          os.path.join(res, 'ltc_sony-1.7.1_O3.csv')])
    # só conta o casamento que virou rótulo: o eboot.csv descarta o ambíguo (função vazia de 8 B)
    rotulos = {int(r['vaddr'], 16): r['nome'] for r in ler_csv(os.path.join(RAIZ, 'symbols', 'eboot.csv'))}
    casadas = {va: c for va, c in casadas.items() if rotulos.get(va) == c[0]}
    decomp = {int(r['vaddr'], 16): int(r['bytes'])
              for r in ler_csv(os.path.join(PROG, 'decompiled.csv'))}
    # uma função decompilada que o Ghidra não separou (uma cópia COMDAT colada na anterior) conta também;
    # uma linha fora do .text ancora dados e não é função (T-63)
    ja = {va for va, _t, _n in funcs}
    funcs = sorted(funcs + [(va, n, f'FUN_{va:08x}') for va, n in decomp.items()
                            if TEXT_DE <= va < TEXT_ATE and va not in ja])

    def classe(va):
        if va in decomp:
            return 'decompiled'
        if va in casadas:
            return 'sdk' if casadas[va][1] in LIBS_SDK else 'third_party'
        return 'todo'

    regioes = []
    for nome, de, ate in REGIOES:
        sel = [(va, tam, n) for va, tam, n in funcs if de <= va < ate]
        tot_b = ate - de
        feito = {'decompiled': [0, 0], 'sdk': [0, 0], 'third_party': [0, 0]}
        for va, tam, n in sel:
            c = classe(va)
            if c != 'todo':
                b = decomp.get(va) or casadas[va][2]
                feito[c][0] += 1
                feito[c][1] += b
        nomeadas = sum(1 for _va, _t, n in sel if not PROVISORIO.match(n))
        regioes.append({
            'region': nome, 'start': f'0x{de:08X}', 'end': f'0x{ate:08X}',
            'functions': len(sel), 'bytes': tot_b, 'named': nomeadas,
            'decompiled': feito['decompiled'], 'sdk_matched': feito['sdk'],
            'third_party_matched': feito['third_party'],
        })

    def soma(chave, i):
        return sum(r[chave][i] for r in regioes)

    feito_b = soma('decompiled', 1) + soma('sdk_matched', 1) + soma('third_party_matched', 1)
    total = {
        'functions': len(funcs),
        'named': sum(r['named'] for r in regioes),
        'decompiled_functions': soma('decompiled', 0),
        'decompiled_bytes': soma('decompiled', 1),
        'matched_functions': soma('decompiled', 0) + soma('sdk_matched', 0) + soma('third_party_matched', 0),
        'matched_bytes': feito_b,
        'text_bytes': TEXT_TAM,
    }
    jogo = regioes[0]
    total['game_decompiled_pct'] = round(100 * jogo['decompiled'][1] / jogo['bytes'], 2)
    total['matched_pct'] = round(100 * feito_b / TEXT_TAM, 2)
    total['named_pct'] = round(100 * total['named'] / max(total['functions'], 1), 2)

    fases, atual = [], None
    with open(os.path.join(RAIZ, 'ACTION_PLAN.md'), encoding='utf-8') as fh:
        for linha in fh:
            m = FASE.match(linha.rstrip())
            if m:
                n = int(m.group(1))
                atual = {'phase': n, 'title': TITULOS.get(n, m.group(2).split('(')[0].strip()),
                         'done': 0, 'partial': 0, 'open': 0}
                fases.append(atual)
            elif atual and CAIXA.match(linha):
                k = {'x': 'done', '~': 'partial', ' ': 'open'}[CAIXA.match(linha).group(1)]
                atual[k] += 1
    # fase atual = a maior fase com algum item feito ou em andamento
    fase_atual = max((f['phase'] for f in fases if f['done'] or f['partial']), default=0)

    return {'eboot': total, 'regions': regioes,
            'battle_prx': {'modules': PRX_N, 'text_bytes': PRX_TEXT, 'functions_est': PRX_FUNCOES,
                           'matched_bytes': 0, 'status': 'not imported yet'},
            'phases': fases, 'current_phase': fase_atual}


def badge(rotulo, valor, cor):
    """SVG no estilo dos badges de shields.io, com largura aproximada por caractere."""
    w1, w2 = 6 * len(rotulo) + 10, 6 * len(valor) + 10
    w = w1 + w2
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="20" role="img" '
            f'aria-label="{rotulo}: {valor}"><title>{rotulo}: {valor}</title>'
            f'<linearGradient id="s" x2="0" y2="100%"><stop offset="0" stop-color="#bbb" '
            f'stop-opacity=".1"/><stop offset="1" stop-opacity=".1"/></linearGradient>'
            f'<clipPath id="r"><rect width="{w}" height="20" rx="3" fill="#fff"/></clipPath>'
            f'<g clip-path="url(#r)"><rect width="{w1}" height="20" fill="#555"/>'
            f'<rect x="{w1}" width="{w2}" height="20" fill="{cor}"/>'
            f'<rect width="{w}" height="20" fill="url(#s)"/></g>'
            f'<g fill="#fff" text-anchor="middle" font-family="Verdana,Geneva,DejaVu Sans,sans-serif" '
            f'font-size="11"><text x="{w1 / 2}" y="14">{rotulo}</text>'
            f'<text x="{w1 + w2 / 2}" y="14">{valor}</text></g></svg>\n')


def cor(pct):
    return '#4c1' if pct >= 90 else '#97ca00' if pct >= 50 else '#dfb317' if pct >= 10 else '#e05d44'


def barra(pct, largura=20):
    cheio = round(pct / 100 * largura)
    return '█' * cheio + '░' * (largura - cheio)


def secao_readme(p, ultima_data):
    e = p['eboot']
    L = [INICIO, '',
         '<!-- Generated by tools/progress.py. Do not edit by hand. -->', '',
         f'**Current phase:** {p["current_phase"]} · **Last measured:** {ultima_data}', '',
         '| Metric (EBOOT `.text`, 3,258,372 bytes) | Functions | Bytes | Progress |',
         '|---|---:|---:|---|',
         f'| Game code decompiled and matching | {e["decompiled_functions"]:,} | '
         f'{e["decompiled_bytes"]:,} | `{barra(e["game_decompiled_pct"])}` {e["game_decompiled_pct"]:.2f}% of game code |',
         f'| Matched byte-for-byte (decompiled + identified libraries) | {e["matched_functions"]:,} | '
         f'{e["matched_bytes"]:,} | `{barra(e["matched_pct"])}` {e["matched_pct"]:.2f}% |',
         f'| Functions with a verified name | {e["named"]:,} of {e["functions"]:,} | | '
         f'`{barra(e["named_pct"])}` {e["named_pct"]:.2f}% |',
         '', '**By region**', '',
         '| Region | Functions | Named | Decompiled | SDK libs matched | 3rd-party matched | Bytes done |',
         '|---|---:|---:|---:|---:|---:|---:|']
    for r in p['regions']:
        feito = r['decompiled'][1] + r['sdk_matched'][1] + r['third_party_matched'][1]
        L.append(f'| {r["region"]} (`{r["start"]}`–`{r["end"]}`) | {r["functions"]:,} | {r["named"]:,} | '
                 f'{r["decompiled"][0]:,} | {r["sdk_matched"][0]:,} | {r["third_party_matched"][0]:,} | '
                 f'{100 * feito / r["bytes"]:.1f}% |')
    b = p['battle_prx']
    L += ['', f'**Battle modules** (`battle_prx/*.prx`): {b["modules"]} modules, {b["text_bytes"]:,} bytes of '
          f'code, ~{b["functions_est"]:,} functions. Status: {b["status"]}.', '',
          '**Roadmap**', '', '| Phase | Done | In progress | Open |', '|---|---:|---:|---:|']
    for f in p['phases']:
        marca = ' ◀ current' if f['phase'] == p['current_phase'] else ''
        L.append(f'| {f["phase"]}. {f["title"]}{marca} | {f["done"]} | {f["partial"]} | {f["open"]} |')
    L += ['', 'History: [`progress/history.csv`](progress/history.csv) · '
          'Raw numbers: [`progress/progress.json`](progress/progress.json)', '', FIM]
    return '\n'.join(L)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    g = ap.add_mutually_exclusive_group()
    g.add_argument('--registrar', action='store_true', help='acrescenta uma linha datada ao histórico')
    g.add_argument('--verificar', action='store_true', help='só confere; sai 1 se algo estiver desatualizado')
    a = ap.parse_args()

    p = medir()
    e = p['eboot']
    hist = os.path.join(PROG, 'history.csv')
    linhas_hist = ler_csv(hist)
    campos = ['date', 'functions', 'named', 'matched_functions', 'matched_bytes',
              'decompiled_functions', 'decompiled_bytes', 'current_phase']
    atual = {k: str(e.get(k, p['current_phase'] if k == 'current_phase' else '')) for k in campos[1:]}
    if a.registrar:
        ult = linhas_hist[-1] if linhas_hist else None
        if not ult or any(ult[k] != atual[k] for k in campos[1:]):
            linhas_hist.append({'date': datetime.date.today().isoformat(), **atual})
    ultima_data = linhas_hist[-1]['date'] if linhas_hist else 'never (run with --registrar)'

    saidas = {
        os.path.join(PROG, 'progress.json'): json.dumps(p, indent=2, ensure_ascii=False) + '\n',
        os.path.join(PROG, 'badge_matched.svg'): badge('matched', f'{e["matched_pct"]:.1f}%', cor(e['matched_pct'])),
        os.path.join(PROG, 'badge_decompiled.svg'): badge('game decompiled', f'{e["game_decompiled_pct"]:.2f}%',
                                                          cor(e['game_decompiled_pct'])),
        os.path.join(PROG, 'badge_named.svg'): badge('named functions', f'{e["named_pct"]:.1f}%', cor(e['named_pct'])),
        os.path.join(PROG, 'badge_phase.svg'): badge('phase', f'{p["current_phase"]} of 5', '#007ec6'),
    }
    if a.registrar or not a.verificar:
        buf = [','.join(campos)] + [','.join(r[k] for k in campos) for r in linhas_hist]
        saidas[hist] = '\n'.join(buf) + '\n'
    readme = os.path.join(RAIZ, 'README.md')
    texto = open(readme, encoding='utf-8').read()
    if INICIO not in texto or FIM not in texto:
        print(f'README.md sem os marcadores {INICIO} / {FIM}')
        return 2
    i, j = texto.index(INICIO), texto.index(FIM) + len(FIM)
    saidas[readme] = texto[:i] + secao_readme(p, ultima_data) + texto[j:]

    if a.verificar:
        velhos = [c for c, s in saidas.items()
                  if not os.path.exists(c) or open(c, encoding='utf-8').read() != s]
        if velhos:
            print('desatualizado (rode: py -X utf8 tools/progress.py):')
            for c in velhos:
                print('  ' + os.path.relpath(c, RAIZ))
            return 1
        print('progresso em dia')
        return 0
    os.makedirs(PROG, exist_ok=True)
    for c, s in saidas.items():
        with open(c, 'w', encoding='utf-8', newline='\n') as fh:
            fh.write(s)
    print(f'EBOOT: {e["matched_pct"]:.2f}% casado byte a byte, {e["game_decompiled_pct"]:.2f}% do código do '
          f'jogo decompilado, {e["named"]:,}/{e["functions"]:,} funções com nome. Fase atual: {p["current_phase"]}.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
