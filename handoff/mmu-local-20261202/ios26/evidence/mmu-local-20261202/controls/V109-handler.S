.text
.global _start
_start:
  bti jc
  cbnz x28, .Lnested
  mov x28, #1
  msr DAIFSet, #15
  mrs x9, ELR_EL1
  mrs x10, ESR_EL1
  mrs x11, FAR_EL1
  mrs x12, SPSR_EL1
  mrs x13, SCTLR_EL1
  mrs x14, SP_EL0
  mov x15, sp
  mrs x24, CurrentEL
  mov x25, x17
  mov x26, x27
  bic x8, x13, #1
  adr x16, .Loff
  tbz x16, #63, .Lgo
  sub x16, x16, x22
  add x16, x16, x23
.Lgo:
  dsb sy
  br x16
.Loff:
  bti jc
  adr x16, vec_base
  msr VBAR_EL1, x16
  isb
  msr SCTLR_EL1, x8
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
  movz w6, #0x8000
  movk w6, #0xffff, lsl #16
1:
  stp w6, w6, [x1], #8
  subs x2, x2, #8
  b.hi 1b
  dsb sy

  ldr x0, [x20, #0x28]
  ldr x1, [x20, #0x38]
  ldr x2, [x20, #0x40]
  cmp x2, #1024
  b.lo .Lnested
  ldr x3, [x20, #0x48]
  cmp x3, #1900
  b.lo .Lnested
  lsl x2, x2, #2
  cmp x1, x2
  b.lo .Lnested
  tst x1, #7
  b.ne .Lnested
  mov x2, #750
  madd x3, x2, x1, x0
  mov x2, #1100
  mul x2, x2, x1
  mov w4, #0xff000000
.Lclear:
  stp w4, w4, [x3], #8
  subs x2, x2, #8
  b.ne .Lclear
  mov x19, x9
  mov x18, #1
  bl .Ldraw
  mov x19, x10
  mov x18, #2
  bl .Ldraw
  mov x19, x11
  mov x18, #3
  bl .Ldraw
  mov x19, x12
  mov x18, #4
  bl .Ldraw
  mov x19, x13
  mov x18, #5
  bl .Ldraw
  mov x19, x14
  mov x18, #6
  bl .Ldraw
  mov x19, x15
  mov x18, #7
  bl .Ldraw
  mov x19, x24
  mov x18, #8
  bl .Ldraw
  mov x19, x25
  mov x18, #9
  bl .Ldraw
  mov x19, x26
  mov x18, #10
  bl .Ldraw
  dsb sy
.Lnested:
  wfe
  b .Lnested
.Ldraw:
  mov x4, #0
.Lchar:
  cmp x4, #0
  b.ne .Lnot0
  mov x3, #0
  b .Lglyph
.Lnot0:
  cmp x4, #1
  b.ne .Lnot1
  mov x3, x18
  b .Lglyph
.Lnot1:
  cmp x4, #2
  b.eq .Lnext
  sub x2, x4, #3
  lsl x2, x2, #2
  mov x3, #60
  sub x2, x3, x2
  lsrv x3, x19, x2
  and x3, x3, #15
.Lglyph:
  adr x16, .Lfont
  mov x2, #7
  madd x16, x3, x2, x16
  mov x5, #0
.Lfontrow:
  ldrb w7, [x16, x5]
  mov x6, #0
.Lbit:
  mov x8, #4
  sub x8, x8, x6
  lsrv w8, w7, w8
  tbz w8, #0, .Lskip
  sub x2, x18, #1
  mov x8, #96
  mul x2, x2, x8
  add x2, x2, #800
  add x2, x2, x5, lsl #3
  madd x2, x2, x1, x0
  mov x8, #48
  mul x8, x4, x8
  add x8, x8, #64
  add x8, x8, x6, lsl #3
  add x2, x2, x8, lsl #2
  mov w3, #0xffffffff
  mov x17, #8
.Lpixelrow:
  mov x29, #8
.Lpixel:
  str w3, [x2], #4
  subs x29, x29, #1
  b.ne .Lpixel
  sub x2, x2, #32
  add x2, x2, x1
  subs x17, x17, #1
  b.ne .Lpixelrow
.Lskip:
  add x6, x6, #1
  cmp x6, #5
  b.lo .Lbit
  add x5, x5, #1
  cmp x5, #7
  b.lo .Lfontrow
.Lnext:
  add x4, x4, #1
  cmp x4, #19
  b.lo .Lchar
  ret
.Lfont:
  .byte 14,17,19,21,25,17,14,4,12,4,4,4,4,14,14,17,1,2,4,8,31,30,1,1,14,1,1,30,2,6,10,18,31,2,2,31,16,16,30,1,1,30,14,16,16,30,17,17,14,31,1,2,4,8,8,8,14,17,17,14,17,17,14,14,17,17,15,1,1,14,14,17,17,31,17,17,17,30,17,17,30,17,17,30,14,17,16,16,16,17,14,30,17,17,17,17,17,30,31,16,16,30,16,16,31,31,16,16,30,16,16,16
  .org 0x600, 0
vec_base:
  bti jc
  mov x17, #0
  b _start
  .space 116, 0
  bti jc
  mov x17, #1
  b _start
  .space 116, 0
  bti jc
  mov x17, #2
  b _start
  .space 116, 0
  bti jc
  mov x17, #3
  b _start
  .space 116, 0
  bti jc
  mov x17, #4
  b _start
  .space 116, 0
  bti jc
  mov x17, #5
  b _start
  .space 116, 0
  bti jc
  mov x17, #6
  b _start
  .space 116, 0
  bti jc
  mov x17, #7
  b _start
  .space 116, 0
  bti jc
  mov x17, #8
  b _start
  .space 116, 0
  bti jc
  mov x17, #9
  b _start
  .space 116, 0
  bti jc
  mov x17, #10
  b _start
  .space 116, 0
  bti jc
  mov x17, #11
  b _start
  .space 116, 0
  bti jc
  mov x17, #12
  b _start
  .space 116, 0
  bti jc
  mov x17, #13
  b _start
  .space 116, 0
  bti jc
  mov x17, #14
  b _start
  .space 116, 0
  bti jc
  mov x17, #15
  b _start
  .space 116, 0
