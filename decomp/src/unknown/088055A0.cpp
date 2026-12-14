// 0x088055A0, 20 B: stores its two arguments in the globals D_08D9A11C and D_08D9A120. Written by the
// local LLM loop (docs/LOCAL_LLM.md).
#include "unknown.h"

extern "C" void func_088055A0(int a, int b)
{
    D_08D9A11C = a;
    D_08D9A120 = b;
}
