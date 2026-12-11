/* Cabecalho minimo para compilar arquivos isolados da LibTomCrypt 1.17 no experimento do
   compilador (Fase 1.4). Nao altera nenhuma linha dos .c originais: __LINE__ continua igual. */
#ifndef TOMCRYPT_H_
#define TOMCRYPT_H_
typedef unsigned int size_t;
#define NULL ((void *)0)
#define ARGTYPE 0
#include "tomcrypt_argchk.h"
#endif
