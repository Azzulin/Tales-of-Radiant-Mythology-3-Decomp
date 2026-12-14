// 0x08845D20, 8 B: returns a pointer 0x4 bytes past its argument.
// Written by the local LLM loop (docs/LOCAL_LLM.md).
#include "unknown.h"

extern "C" void* func_08845D20(void* p)
{
    return (char*)p + 0x4;
}
