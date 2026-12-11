#ifndef RM3_UNKNOWN_FUNCTIONS_H
#define RM3_UNKNOWN_FUNCTIONS_H

/*
 * Functions still in assembly, and globals of files not decompiled yet, that C/C++ code calls or reads.
 * They keep splat's names (func_XXXXXXXX, D_XXXXXXXX) with C linkage, so C++ and assembly refer to the
 * same symbol; the address comes from the original binary at each use. Sorted by address. A member
 * function goes in its class's header instead.
 */

struct Unk0883B1F8;

extern "C" {
int func_0881B344(void* a, void* b, void (*cb)());
void func_0881B484();
Unk0883B1F8* func_08837DA4(void* key);
int func_0883ACD4(Unk0883B1F8* r, int what);
int func_0883B1F8(Unk0883B1F8* r);
void func_08AAF5D0(void* p);
void func_08AAF62C(void* p);

extern int D_08D46CF0;   /* three globals of other files that 0x0895136C adds up */
extern int D_08D46CF4;
extern int D_08D46D08;
}

#endif
