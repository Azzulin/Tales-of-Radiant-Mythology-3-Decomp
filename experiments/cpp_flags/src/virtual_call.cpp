// 0x0880B5FC, 40 B: call the 5th virtual function (vtable slot 4) of the object at +0x04.
struct Handler {
    virtual void v0();
    virtual void v1();
    virtual void v2();
    virtual void v3();
    virtual void v4();
};

struct HandlerOwner {
    int m_00;
    Handler* m_handler;   // +0x04
};

extern "C" void f_0880B5FC(HandlerOwner* o)
{
    o->m_handler->v4();
}
