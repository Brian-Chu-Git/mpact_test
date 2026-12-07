.section .text
.globl _start
_start:
  la t0, arguments
  la t1, tohost
  sw t0, 0(t1)
  li t0, 1
  la t1, tohost_ready
  sb t0, 0(t1)
1: j 1b
.section .data
.balign 8
arguments: .dword 93, 7, 0, 0, 0, 0, 0, 0
.globl tohost, tohost_ready, fromhost, fromhost_ready
tohost: .dword 0
fromhost: .dword 0
tohost_ready: .byte 0
fromhost_ready: .byte 0
