// 0x08845AF0, 8 B: returns a pointer 0xF0 bytes past its argument.
// Written by the local LLM loop (docs/LOCAL_LLM.md).
#include "unknown.h"

extern "C" void* func_08845AF0(void* p)
{
    return (char*)p + 0xF0;
}
