"""Mutation testing (the open equivalent of Synopsys Certitude / YosysHQ MCY) and a stuck-at fault
campaign for diagnostic coverage (the open equivalent of a Z01X-style safety fault campaign).

  RTL level : `prep` netlist, random mutations (inv / const0 / const1 / cnot0 / cnot1) -> does the
              SystemVerilog bench (white-box checks on) kill the mutant?  Mutation score qualifies the bench.
  Gate level: `synth` netlist, const0/const1 only = stuck-at-0/1 on cell ports.  Each fault is
              classified by what the host would see:
                 masked      bench passes (fault has no observable effect)
                 detected    an error flag / ack / fault behaviour differs from expected (observable)
                 dangerous   wrong read data with the flags the host expects -> silent data corruption

Usage: run_mutants.py [--rtl N] [--gate N] [--seed S] [--soak OPS] [--jobs J]
Writes mutants/ (git-ignored) and report.md next to this file.
"""
import argparse, os, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RTL = [str(ROOT / "rtl" / f) for f in ("ecc_pkg.sv", "ecc_enc.sv", "ecc_dec.sv", "ecc_mem_ctrl.sv")]
TB = [str(ROOT / "tb/sv/ecc_ref_pkg.sv"), str(ROOT / "tb/sv/tb_ecc.sv")]
READ = f"read_verilog -sv {' '.join(RTL)}; chparam -set INJECT 1 ecc_mem_ctrl; "
LEVEL = {"rtl": READ + "prep -top ecc_mem_ctrl; flatten; ",
         "gate": READ + "synth -top ecc_mem_ctrl; flatten; "}


def yosys(script, log):
    r = subprocess.run(["yosys", "-q", "-l", str(log), "-s", str(script)], capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"yosys failed, see {log}\n{r.stderr[-1500:]}")


def list_mutations(level, n, seed, out):
    script = out / f"list_{level}.ys"
    script.write_text(LEVEL[level] + f"mutate -list {n} -seed {seed} -o {out}/list_{level}.txt\n")
    yosys(script, out / f"list_{level}.log")
    lines = [l.strip() for l in (out / f"list_{level}.txt").read_text().splitlines() if l.startswith("mutate")]
    if level == "gate":  # stuck-at only
        lines = [l for l in lines if " -mode const0 " in l or " -mode const1 " in l]
    return lines


def build_mutant(level, idx, cmd, out):
    v = out / f"{level}_{idx}.v"
    script = out / f"{level}_{idx}.ys"
    script.write_text(LEVEL[level] + cmd + f"\nwrite_verilog -noattr {v}\n")
    yosys(script, out / f"{level}_{idx}.log")
    return v


def build_base(level, idx, out):
    """Same script as the mutant minus the mutate line. Yosys auto-names differ between otherwise
    unrelated runs, so only this per-mutant twin is a valid 'was the mutation applied' reference."""
    v = out / f"{level}_{idx}_base.v"
    script = out / f"{level}_{idx}_base.ys"
    script.write_text(LEVEL[level] + f"write_verilog -noattr {v}\n")
    yosys(script, out / f"{level}_{idx}_base.log")
    return v.read_text()


def run_bench(v, soak, out, tag):
    vvp = out / f"{tag}.vvp"
    define = "-DMUTANT" if tag.startswith("rtl") else "-DGLS"   # RTL mutants keep the white-box checks
    c = subprocess.run(["iverilog", "-g2012", define, "-o", str(vvp), str(v), *TB], capture_output=True, text=True)
    if c.returncode:
        return "compile-error", c.stderr[-300:]
    r = subprocess.run(["vvp", "-n", str(vvp), f"+soak={soak}", "+timeout=3000000"], capture_output=True, text=True, timeout=600)
    vvp.unlink(missing_ok=True)
    return ("survived" if "TB RESULT: PASS" in r.stdout else "killed"), r.stdout


def classify(stdout):
    """How the fault shows up at the ports."""
    data = bool(re.search(r"ERROR .*(rdata @|readback|read data|write data)", stdout))
    flags = bool(re.search(r"ERROR .*(flags|flag |fault|detected|corrected|scrubbed|clean|acks|ack )", stdout))
    hang = "watchdog" in stdout
    if hang or flags:
        return "detected"
    if data:
        return "dangerous"
    return "detected"  # other observable mismatch (coverage holes etc.)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rtl", type=int, default=100)
    ap.add_argument("--gate", type=int, default=200)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--soak", type=int, default=300)
    ap.add_argument("--jobs", type=int, default=os.cpu_count() or 4)
    ap.add_argument("--out", type=Path, default=HERE, help="where mutants/ and report.md go")
    a = ap.parse_args()
    out = a.out / "mutants"
    out.mkdir(parents=True, exist_ok=True)

    plan = [("rtl", i, c) for i, c in enumerate(list_mutations("rtl", a.rtl, a.seed, out))] if a.rtl else []
    plan += [("gate", i, c) for i, c in enumerate(list_mutations("gate", a.gate * 2, a.seed, out)[: a.gate])] if a.gate else []
    print(f"{len(plan)} mutants to run with {a.jobs} jobs")

    def job(item):
        level, i, cmd = item
        v = build_mutant(level, i, cmd, out)
        src = " ".join(re.findall(r"-src (\S+)", cmd)[:1]) or "?"
        mode = re.search(r"-mode (\S+)", cmd).group(1)
        wire = (re.search(r"-wire (\S+)", cmd) or [None, "-"])[1]
        if v.read_text() == build_base(level, i, out):
            return level, i, mode, wire, src, "noop", "noop"
        verdict, log = run_bench(v, a.soak, out, f"{level}_{i}")
        return level, i, mode, wire, src, verdict, (classify(log) if verdict == "killed" else "masked")

    with ThreadPoolExecutor(a.jobs) as ex:
        results = list(ex.map(job, plan))

    lines = ["# Mutation testing and stuck-at fault campaign", "",
             f"Seed {a.seed}, soak {a.soak} ops per run, bench `tb/sv/tb_ecc.sv` (RTL mutants: white-box checks on; gate faults: ports only).", ""]
    for level, title in (("rtl", "RTL mutation score (bench qualification)"), ("gate", "Gate-level stuck-at faults (diagnostic coverage)")):
        allr = [r for r in results if r[0] == level]
        noop = sum(r[5] == "noop" for r in allr)
        rs = [r for r in allr if r[5] != "noop"]
        if not rs:
            continue
        killed = sum(r[5] == "killed" for r in rs)
        lines += [f"## {title}", "", f"| Mutants | Killed | Survived | Score | Not applied by Yosys (excluded) |", "|---|---|---|---|---|",
                  f"| {len(rs)} | {killed} | {len(rs) - killed} | {100 * killed / len(rs):.1f} % | {noop} |", ""]
        if level == "gate":
            det = sum(r[6] == "detected" for r in rs); dang = sum(r[6] == "dangerous" for r in rs); mask = sum(r[6] == "masked" for r in rs)
            dc = 100 * det / (det + dang) if det + dang else 0
            lines += ["| Outcome | Count | Meaning |", "|---|---|---|",
                      f"| detected | {det} | host sees a flag / ack / fault difference |",
                      f"| dangerous undetected | {dang} | wrong data, flags as expected (silent) |",
                      f"| masked | {mask} | no observable effect at the ports |",
                      f"| **diagnostic coverage** | **{dc:.1f} %** | detected / (detected + dangerous) |", ""]
        surv = [r for r in rs if r[5] != "killed"]
        if surv:
            lines += ["Survivors:", "", "| # | mode | wire | source |", "|---|---|---|---|"]
            lines += [f"| {r[1]} | {r[2]} | {r[3]} | {r[4]} |" for r in surv]
            lines.append("")
        dang_rows = [r for r in rs if r[6] == "dangerous"]
        if dang_rows:
            lines += ["Dangerous undetected (silent data corruption):", "", "| # | mode | wire | source |", "|---|---|---|---|"]
            lines += [f"| {r[1]} | {r[2]} | {r[3]} | {r[4]} |" for r in dang_rows]
            lines.append("")
    (a.out / "report.md").write_text("\n".join(lines))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
