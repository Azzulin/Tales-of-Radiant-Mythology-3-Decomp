// 0x088386B0 (alfa_0ECCA101), 40 B: is bit n of the bit array at +0x144 clear?
struct BitOwner {
    char pad[0x144];
    unsigned int bits[8];
};

extern "C" int f_088386B0(BitOwner* o, int n)
{
    return (o->bits[n >> 5] & (1 << (n & 31))) == 0;
}
