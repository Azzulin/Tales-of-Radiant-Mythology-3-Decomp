// 0x088065D4, 8 B: returns a pointer 0x420 bytes past its argument.
// Written by the local LLM loop (docs/LOCAL_LLM.md).
#include "unknown.h"

extern "C" void* func_088065D4(void* p)
{
    return (char*)p + 0x420;
}
