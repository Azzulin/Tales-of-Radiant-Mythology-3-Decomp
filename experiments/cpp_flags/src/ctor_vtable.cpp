// 0x0882C2C4 (alfa_5F56F1BA), 40 B: constructor of a class with a vtable at 0x08B2E8D0.
// Matches as an initializer list in declaration order (most body orders do not).
class Task {
public:
    Task(int owner);
    virtual ~Task();
    int m_owner; int m_08; int m_0C; int m_kind; int m_14;
};
Task::Task(int owner) : m_owner(owner), m_08(0), m_0C(0), m_kind(8), m_14(0) {}
