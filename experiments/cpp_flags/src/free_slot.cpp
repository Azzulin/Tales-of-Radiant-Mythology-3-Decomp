// 0x08845D28 (alfa_12B9205A), 44 B: put p in the first empty slot of 16 at +0x104.
struct SlotOwner {
    char pad[0x104];
    void* slot[16];
};

extern "C" void f_08845D28(SlotOwner* o, void* p)
{
    for (int i = 0; i < 16; i++) {
        if (o->slot[i] == 0) {
            o->slot[i] = p;
            return;
        }
    }
}
