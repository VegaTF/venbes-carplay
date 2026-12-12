#include <x.h>
_Static_assert(cpu_to_le32(0x11223344u) == 0x11223344u, "x.h picked the big-endian branch: payloads would be byte-swapped");
_Static_assert(cpu_to_le16(0x1122) == 0x1122, "x.h picked the big-endian branch");
int main(void) { return 0; }
