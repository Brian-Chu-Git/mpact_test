.section .text
.globl _start
_start:
  auipc x6, 0
  addi x6, x6, 16
  jalr x5, 1(x6)
  nop
target:
  nop
  j target
