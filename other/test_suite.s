.section .text
.global _start

_start:
    # -------------------------------------------------------------
    # 1. Upper Immediate Instructions (2 instructions)
    # -------------------------------------------------------------
    lui x1, 0x12345         # LUI: x1 (ra) = 0x12345000
    auipc x2, 0x0           # AUIPC: x2 (sp) = current PC (0x80000004)

    # -------------------------------------------------------------
    # 2. Register-Immediate ALU & Shift (9 instructions)
    # -------------------------------------------------------------
    addi x5, x0, 10         # ADDI: x5 (t0) = 10
    addi x6, x0, -5         # ADDI: x6 (t1) = -5
    slti x7, x6, 0          # SLTI: x7 (t2) = 1 (signed: -5 < 0)
    sltiu x8, x6, 10        # SLTIU: x8 (s0) = 0 (unsigned comparison)
    xori x9, x5, 0xFF       # XORI: x9 (s1) = 10 ^ 255 = 245
    ori x10, x5, 0xF0       # ORI: x10 (a0) = 10 | 240 = 250
    andi x11, x5, 0x0E      # ANDI: x11 (a1) = 10 & 14 = 10
    slli x12, x5, 2         # SLLI: x12 (a2) = 10 << 2 = 40
    srli x13, x5, 1         # SRLI: x13 (a3) = 10 >> 1 = 5
    srai x14, x6, 1         # SRAI: x14 (a4) = -5 >> 1 = -3 (sign extended)

    # -------------------------------------------------------------
    # 3. Register-Register ALU & Shift (10 instructions)
    # -------------------------------------------------------------
    add x15, x5, x6         # ADD: x15 (a5) = 10 + (-5) = 5
    sub x16, x5, x6         # SUB: x16 (a6) = 10 - (-5) = 15
    sll x17, x5, x13        # SLL: x17 (a7) = 10 << 5 = 320
    slt x18, x6, x5         # SLT: x18 (s2) = 1 (-5 < 10 signed)
    sltu x19, x6, x5        # SLTU: x19 (s3) = 0 (unsigned)
    xor x20, x5, x6         # XOR: x20 (s4) = 10 ^ -5
    srl x21, x5, x13        # SRL: x21 (s5) = 10 >> 5 = 0
    sra x22, x6, x13        # SRA: x22 (s6) = -5 >> 5 = -1
    or x23, x5, x6          # OR: x23 (s7) = 10 | -5
    and x24, x5, x6         # AND: x24 (s8) = 10 & -5

    # -------------------------------------------------------------
    # 4. Memory Stores (3) & Loads (5)
    # -------------------------------------------------------------
    lui x25, 0x80010        # Base address for scratch memory (0x80010000)
    sw x5, 0(x25)           # SW: Store word 10
    sh x6, 4(x25)           # SH: Store halfword -5
    sb x9, 6(x25)           # SB: Store byte 245
    lw x26, 0(x25)          # LW: Load word -> x26 = 10
    lh x27, 4(x25)          # LH: Load halfword signed -> x27 = -5
    lhu x28, 4(x25)         # LHU: Load halfword unsigned -> x28 = 65531 (0xFFFB)
    lb x29, 6(x25)          # LB: Load byte signed -> x29 = -11 (0xF5)
    lbu x30, 6(x25)         # LBU: Load byte unsigned -> x30 = 245 (0xF5)

    # -------------------------------------------------------------
    # 5. Control Transfer: Jumps (2) & Branches (6)
    # -------------------------------------------------------------
    jal x1, test_branches   # JAL: Jump to test_branches, x1 = return address

test_jalr_target:
    jalr x0, 0(x1)          # JALR: Return back to caller

test_branches:
    beq x5, x5, b_bne       # BEQ: 10 == 10 -> branch taken
    ebreak                  # Fail sentinel

b_bne:
    bne x5, x6, b_blt       # BNE: 10 != -5 -> branch taken
    ebreak

b_blt:
    blt x6, x5, b_bge       # BLT: -5 < 10 -> branch taken
    ebreak

b_bge:
    bge x5, x6, b_bltu      # BGE: 10 >= -5 -> branch taken
    ebreak

b_bltu:
    bltu x5, x6, b_bgeu     # BLTU: 10 < 0xFFFFFFFB -> branch taken
    ebreak

b_bgeu:
    bgeu x6, x5, branch_done # BGEU: 0xFFFFFFFB >= 10 -> branch taken
    ebreak

branch_done:
    jal x1, test_jalr_target # Jump to target, which returns immediately

    # -------------------------------------------------------------
    # 6. System & Fence (3 instructions)
    # -------------------------------------------------------------
    fence                   # FENCE: Memory fence barrier
    ecall                   # ECALL: Environment call
    ebreak                  # EBREAK: Stop simulation cleanly

exit_success:
    li t0, 1                # HTIF exit code 0 -> (0 << 1) | 1 = 1
    la t1, tohost
    sw t0, 0(t1)            # Signal simulator to stop cleanly
1:
    jal x0, 1b              # Spin until simulator intercepts tohost write

.section .tohost, "aw", @progbits
.align 6
.global tohost
tohost:
    .dword 0
.align 6
.global fromhost
fromhost:
    .dword 0