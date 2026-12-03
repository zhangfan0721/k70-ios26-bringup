.text
.global _start
_start:
  mrs x27, VBAR_EL1
  mov x28, #0
  adr x16, vectors
  tbnz x16, #63, 1f
  add x16, x16, x22
  sub x16, x16, x23
1:
  dsb sy
  msr VBAR_EL1, x16
  isb
  mov x0, #0x300000
  b continuation
