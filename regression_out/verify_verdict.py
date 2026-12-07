"""Check observable HTIF pass/fail in real batch and debugger invocations."""
import json
from pathlib import Path
import re
import subprocess

work = Path('/home/brian_chu/mpact-sim-codelabs/regression_out')
evidence = Path('/home/brian_chu/mpact-sim-codelabs/regression_out/evidence')
out = work / "observations" / "verdicts"
out.mkdir(parents=True, exist_ok=True)
sim = work / "rv32i_sim"
suite = work / "test_suite.elf"
source = (evidence / "mpact_test/other/test_suite.s").read_text()
summary = {}


def assemble(name, contents):
    asm = out / f"{name}.s"
    elf = out / f"{name}.elf"
    asm.write_text(contents)
    subprocess.run(["clang", "--target=riscv32-unknown-elf", "-march=rv32i", "-mabi=ilp32",
                    "-nostdlib", "-fuse-ld=lld", "-Wl,-Ttext=0x80000000,-e,_start,--no-relax",
                    str(asm), "-o", str(elf)], check=True)
    return elf


def run(name, elf, status, steps=(), guest=None):
    mode = ["--interactive"] if steps else []
    commands = "\n".join([*steps, "quit", ""]) if steps else ""
    process = subprocess.run([str(sim), *mode, f"--output_dir={out}", str(elf)],
                             input=commands.encode(), capture_output=True, timeout=15)
    (out / f"{name}.stdin.txt").write_text(commands)
    (out / f"{name}.stdout.txt").write_bytes(process.stdout)
    (out / f"{name}.stderr.txt").write_bytes(process.stderr)
    stdout = process.stdout.decode()
    stderr = process.stderr.decode()
    summary[name] = {"process_exit": process.returncode, "guest_exit": guest}
    assert process.returncode == status, (name, process.returncode, stderr)
    assert "Error:" not in stdout, (name, stdout)
    if guest is not None:
        assert re.findall(r"^Guest exit status: (\d+)$", stderr, re.M) == [str(guest)], stderr
    return stdout


def symbol(elf, name):
    listing = subprocess.check_output(["nm", "-n", str(elf)], text=True)
    return int(re.search(r"^([0-9a-fA-F]+)\s+\w\s+" + name + "$", listing, re.M)[1], 16)


def assert_word(stdout, elf, name, value):
    address = symbol(elf, name)
    reads = re.findall(r"\[([a-fA-F0-9]+)\]\s*=\s*([a-fA-F0-9]+)", stdout)
    assert (address, value) in [(int(a, 16), int(v, 16)) for a, v in reads], (name, reads)


run("batch-pass", suite, 0, guest=0)
checks = ["mem get tohost x32", "mem get tohost_ready x8"]
positive = run("interactive-pass", suite, 0, ["run", *checks], guest=0)
assert_word(positive, suite, "tohost", 1)
assert_word(positive, suite, "tohost_ready", 1)

changed = run("changed-add", suite, 1, ["step 20", "reg get x15", "reg set x15 6",
                                       "reg get x15", "run", "reg get x15", *checks], guest=1)
assert re.findall(r"x15 = (\w+)", changed) == ["5", "6", "6"], changed
assert_word(changed, suite, "tohost", 3)
assert_word(changed, suite, "tohost_ready", 1)

# Change exactly one expected result in a separate copy, then let batch mode finish on its own.
assert source.count("check_result x15, 5") == 1
wrong = assemble("wrong-expected", source.replace("check_result x15, 5", "check_result x15, 6"))
run("batch-fail", wrong, 1, guest=1)

wrong_branch = assemble("wrong-branch", source.replace("beq x5, x5, b_bne", "bne x5, x5, b_bne"))
run("branch-fallthrough", wrong_branch, 1, guest=1)

# Keep both the immediate and link register observable. Applying the mask to rs1 too early fails here.
jump = assemble("jalr-immediate", """.section .text
.globl _start
_start:
  auipc x6, 0
  addi x6, x6, 16
  jalr x5, 1(x6)
  nop
target:
  nop
  j target
""")
actual = run("jalr-immediate", jump, 0, ["step 2", "reg get pc", "reg get x6",
                                          "step 1", "reg get pc", "reg get x5"])
assert re.findall(r"\b(pc|x5|x6) = (\w+)", actual) == [
    ("pc", "80000008"), ("x6", "80000010"), ("pc", "80000010"), ("x5", "8000000c")
], actual

# The pinned HTIF library also accepts sys_exit via an aligned syscall block.
syscall = assemble("sys-exit", """.section .text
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
""")
run("sys-exit-seven", syscall, 7, guest=7)
(out / "results.json").write_text(json.dumps(summary, indent=2) + "\n")
print(json.dumps(summary, indent=2))
