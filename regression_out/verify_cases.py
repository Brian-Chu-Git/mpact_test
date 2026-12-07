"""Verify the repaired RV32I simulator with the preserved ELF inputs."""

import hashlib
from pathlib import Path
import re
import subprocess
import sys
import tempfile


SIMULATOR = Path('/home/brian_chu/.cache/bazel/_bazel_brian_chu/9921c083a1178bae1d7e2b8d087f5eda/execroot/com_google_mpact-sim-codelabs/bazel-out/k8-fastbuild/bin/other/rv32i_sim')
EVIDENCE = Path('/home/brian_chu/patch_pkg/inputs')
OBSERVATIONS = Path('/home/brian_chu/mpact-sim-codelabs/regression_out/observations')
ENTRY = 0x80000000
REGISTER_READ = re.compile(r"\b(pc|x[0-9]+)\s*=\s*(?:0x)?([0-9a-f]+)\b", re.IGNORECASE)
ELF_SHA256 = {
    "ADD.elf": "2b4709864f7762173369adae2aca0a03592bdf260fdb8747bef6d8362ec0655d",
    "SRL.elf": "96ddc5f953c360672bb0e0a3bf97481548e4ddc6046bf72966dd0328bb115e75",
    "SRA.elf": "3422bc961fbe0e4ec3279f816c253d7c567fa2ba1833fd3dd3597b579af1cbea",
    "brian-baseline.elf": "6000d4be713a444ac31a22b8c44ae3391c84f60e6b3a280f8ca084fe754af293",
}


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def register_reads(stdout):
    return [
        (register.lower(), int(value, 16))
        for register, value in REGISTER_READ.findall(stdout)
    ]


def arithmetic_cases():
    for name, setup, rs1, value, rs2, rd, expected in (
        ("ADD", 3, "x26", 0x7FFFFFFF, "x28", "x20", 0x80000000),
        ("SRL", 2, "x19", 0x80000000, "x16", "x25", 0x40000000),
        ("SRA", 2, "x26", 0x80000000, "x25", "x8", 0xC0000000),
    ):
        commands = [
            "reg get pc", f"step {setup}", "reg get pc", f"reg get {rs1}",
            f"reg get {rs2}", "step 1", "reg get pc", f"reg get {rd}",
        ]
        before = ENTRY + 4 * setup
        readings = [
            ("pc", ENTRY), ("pc", before), (rs1, value), (rs2, 1),
            ("pc", before + 4), (rd, expected),
        ]
        yield name, f"{name}.elf", commands, readings


def jalr_cases():
    for label, source in (("aligned", 0x800000B8), ("odd", 0x800000B9)):
        commands = ["step 39", "reg get pc"]
        if label == "odd":
            commands.append(f"reg set x1 {source:#x}")
        commands.extend(["reg get x1", "step 1", "reg get pc"])
        readings = [("pc", 0x80000080), ("x1", source), ("pc", 0x800000B8)]
        yield f"jalr-{label}", "brian-baseline.elf", commands, readings


def verify_case(directory, name, filename, commands, expected):
    case_dir = directory / name
    case_dir.mkdir()
    stdin = ("\n".join([*commands, "quit"]) + "\n").encode("ascii")
    (case_dir / "stdin.txt").write_bytes(stdin)
    argv = [
        str(SIMULATOR), "--interactive", f"--output_dir={case_dir}",
        str(EVIDENCE / filename),
    ]
    try:
        completed = subprocess.run(
            argv, cwd=case_dir, input=stdin, capture_output=True, timeout=30,
        )
    except subprocess.TimeoutExpired as error:
        (case_dir / "stdout.txt").write_bytes(error.stdout or b"")
        (case_dir / "stderr.txt").write_bytes(error.stderr or b"")
        raise RuntimeError(f"{name}: debugger timed out") from error
    (case_dir / "stdout.txt").write_bytes(completed.stdout)
    (case_dir / "stderr.txt").write_bytes(completed.stderr)
    stdout = completed.stdout.decode("utf-8", errors="replace")
    observed = register_reads(stdout)
    if (
        completed.returncode != 0
        or completed.stderr
        or "error:" in stdout.lower()
        or "illegal instruction" in stdout.lower()
        or observed != expected
    ):
        raise RuntimeError(
            f"{name}: exit={completed.returncode}, observed={observed!r}, "
            f"expected={expected!r}. See {case_dir}."
        )
    print(f"{name}: " + ", ".join(f"{reg}={value:#010x}" for reg, value in observed))


def main():
    for filename, expected in ELF_SHA256.items():
        if sha256(EVIDENCE / filename) != expected:
            raise RuntimeError(f"Unexpected SHA-256 for preserved ELF: {filename}")
    simulator_hash = sha256(SIMULATOR)
    OBSERVATIONS.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="verify-cases-", dir=OBSERVATIONS))
    print(f"Simulator SHA-256: {simulator_hash}")
    print(f"Observations: {directory}", flush=True)
    failed = []
    for case in (*arithmetic_cases(), *jalr_cases()):
        try:
            verify_case(directory, *case)
        except (OSError, RuntimeError) as error:
            failed.append(case[0])
            print(error, file=sys.stderr)
    if failed:
        print("Failed checks: " + ", ".join(failed), file=sys.stderr)
        return 1
    print("All five register/PC checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
