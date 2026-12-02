// Stage-3 witness derived from the official entry probe.
// Never access framebuffer or stack after the native ISB.
// Linked into V87's verified 0x60-byte stage-3 cave.
// Delay is elapsed CNTPCT ticks (modulo 2^64), scaled by live CNTFRQ.
// Zero CNTFRQ or a returned SYSTEM_RESET parks here: negative = inconclusive.
.text
.global _start
_start:
  mov x0, #0x300000
  mrs x4, cntfrq_el0
  cbz x4, .Lpark
  mov x2, #DELAY_SECONDS
  mul x2, x4, x2
  isb
  mrs x3, cntpct_el0
.Lwait:
  isb
  mrs x1, cntpct_el0
  sub x1, x1, x3
  cmp x1, x2
  b.lo .Lwait
  movz w0, #0x0009
  movk w0, #0x8400, lsl #16
  mov x1, xzr
  mov x2, xzr
  mov x3, xzr
  smc #0
.Lpark:
  wfe
  b .Lpark
