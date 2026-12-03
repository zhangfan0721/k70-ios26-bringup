.text
.global _start
_start:
  adr x7, _start
  tbz x7, #63, .Lpark
  adr x16, .Lphysical
  sub x16, x16, x22
  add x16, x16, x23
  tbnz x16, #63, .Lpark
  br x16
.Lphysical:
  bti jc
  adr x7, .Lphysical
  tbnz x7, #63, .Lpark
  mrs x7, SCTLR_EL1
  tbz x7, #0, .Lpark
  bic x7, x7, #1
  dsb sy
  adr x16, vectors
  msr VBAR_EL1, x16
  isb
  msr SCTLR_EL1, x7
  isb

  ldr x1, [x20, #0x28]
  ldr x2, [x20, #0x38]
  ldr x3, [x20, #0x48]
  mul x2, x2, x3
  lsr x2, x2, #4
  bic x2, x2, #7
  mov x4, #3
  mul x5, x2, x4
  add x1, x1, x5
  movz w6, #0xffff
  movk w6, #0xff00, lsl #16
1:
  stp w6, w6, [x1], #8
  subs x2, x2, #8
  b.hi 1b
  dsb sy
.Lpark:
  wfe
  b .Lpark
