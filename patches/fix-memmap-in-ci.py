
import sys
p = sys.argv[1]
old = '  {"DRAM gap 0xE671D000", 0xE671D000, 0x190E3000, AddMem, SYS_MEM, SYS_MEM_CAP, Conv, WRITE_BACK_XN},'
new = ('  // vermeer XNU: advertised SYS_MEM but a 256 MiB window at 0xE6804000 faults\n'
       '  // on first write; reserve this run so the allocator picks a writable bank.\n'
       '  {"DRAM gap 0xE671D000", 0xE671D000, 0x190E3000, AddMem, MEM_RES, SYS_MEM_CAP, Reserv, WRITE_BACK_XN},')
t = open(p, encoding="utf-8").read()
assert t.count(old) == 1, "target line count != 1"
t = t.replace(old, new, 1)
open(p, "w", encoding="utf-8").write(t)
print("memmap gap reserved; MEM_RES/Reserv, map attributes unchanged")
