#!/usr/bin/env python3
"""Baixa o código de terceiros usado no experimento do compilador para experimentos/compilador/terceiros/.

Versão e SHA-256 fixos: a LibTomCrypt 1.17 é a versão cujo número de linha das checagens bate com o
jogo (P-101). Só biblioteca padrão.

    py -X utf8 experimentos/compilador/baixa_terceiros.py
"""
import hashlib
import io
import os
import sys
import tarfile
import urllib.request

PACOTES = [
    ('libtomcrypt-1.17', 'https://codeload.github.com/libtom/libtomcrypt/tar.gz/refs/tags/1.17',
     '2b5aa5f930879f3699cd5b39fcefac0107df0ccdfa6e8567b902a37f303792ad'),
]


def main():
    destino = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'terceiros')
    os.makedirs(destino, exist_ok=True)
    for nome, url, sha in PACOTES:
        if os.path.isdir(os.path.join(destino, nome)):
            print(f'{nome}: já existe')
            continue
        b = urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'rm3-decomp'})).read()
        if hashlib.sha256(b).hexdigest() != sha:
            print(f'{nome}: SHA-256 diferente do esperado; nada extraído')
            return 1
        tarfile.open(fileobj=io.BytesIO(b)).extractall(destino, filter='data')
        print(f'{nome}: ok')
    return 0


if __name__ == '__main__':
    sys.exit(main())
