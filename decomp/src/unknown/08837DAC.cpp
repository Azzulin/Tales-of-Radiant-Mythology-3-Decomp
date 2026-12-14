// 0x08837DAC, 24 B: 3 neighbouring functions, written by the local LLM loop (docs/LOCAL_LLM.md).
#include "unknown.h"

// 0x08837DAC, 8 B: returns a pointer 0x2DC bytes past its argument.
extern "C" void* func_08837DAC(void* p)
{
    return (char*)p + 0x2DC;
}

// 0x08837DB4, 8 B: returns a pointer 0x318 bytes past its argument.
extern "C" void* func_08837DB4(void* p)
{
    return (char*)p + 0x318;
}

// 0x08837DBC, 8 B: returns a pointer 0x330 bytes past its argument.
extern "C" void* func_08837DBC(void* p)
{
    return (char*)p + 0x330;
}
