import math
from pathlib import Path
from dataclasses import dataclass, field
from typing import Dict

# ==================== Constants ====================
R = 1.987           # cal / (mol * K)
EPS = 1e-30
MAX_N = 200
T37 = 310.15        # 37 C in K
KELVIN = 273.15


# ==================== Utilities ====================
_COMP = str.maketrans("ACGTacgt", "TGCAtgca")


def complement(seq: str) -> str:
    return seq.translate(_COMP)


def revcomp(seq: str) -> str:
    return complement(seq)[::-1]


def is_self_complementary(seq: str) -> bool:
    return seq.upper() == revcomp(seq).upper()


def gc_content(seq: str) -> float:
    s = seq.upper()
    return 0.0 if not s else (s.count("G") + s.count("C")) / len(s)


def validate_sequence(seq: str):
    s = (seq or "").strip().upper()
    if not s:
        return None, "empty sequence"
    import re
    if not re.fullmatch(r"[ACGT]+", s):
        return None, "only A/C/G/T allowed"
    if len(s) < 2:
        return None, "sequence must be >= 2 nt"
    return s, None


def comb(n: float, k: float) -> float:
    """Combinatorial C(n, k) for integer-valued floats."""
    ni = int(n)
    ki = int(k)
    if ni < 0 or ki < 0 or ki > ni:
        return 0.0
    if ki == 0 or ki == ni:
        return 1.0
    ki = min(ki, ni - ki)
    r = 1.0
    for i in range(ki):
        r = r * (ni - i) / (i + 1)
    return r


# ==================== Thermodynamic (NN) parameters ====================
@dataclass
class NNParam:
    nn_dH: Dict[str, float] = field(default_factory=dict)
    nn_dS: Dict[str, float] = field(default_factory=dict)
    nn_dG37: Dict[str, float] = field(default_factory=dict)
    init_dH: float = 0.2
    init_dS: float = -5.7
    term_at_dH: float = 2.2
    term_at_dS: float = 6.9
    sym_dS: float = -1.4
    source: str = "SantaLucia & Hicks 2004"

    @classmethod
    def default_santalucia(cls) -> "NNParam":
        p = cls()
        data = {
            "AA/TT": (-7.9, -22.2, -1.00),
            "AT/TA": (-7.2, -20.4, -0.88),
            "TA/AT": (-7.2, -21.3, -0.58),
            "CA/GT": (-8.5, -22.7, -1.45),
            "GT/CA": (-8.4, -22.4, -1.44),
            "CT/GA": (-7.8, -21.0, -1.28),
            "GA/CT": (-8.2, -22.2, -1.30),
            "CG/GC": (-10.6, -27.2, -2.17),
            "GC/CG": (-9.8, -24.4, -2.24),
            "GG/CC": (-8.0, -19.9, -1.84),
        }
        for key, (dH, dS, dG) in data.items():
            p.nn_dH[key] = dH
            p.nn_dS[key] = dS
            p.nn_dG37[key] = dG
        return p

    @classmethod
    def from_file(cls, path) -> "NNParam":
        p = cls()
        p.source = f"file: {Path(path).name}"
        with open(path, "r", encoding="utf-8") as f:
            for raw in f:
                line = raw.strip()
                if not line or line.startswith("#"):
                    continue
                parts = line.split("\t") if "\t" in line else line.split()
                if len(parts) < 3:
                    continue
                block, key = parts[0].strip().upper(), parts[1].strip()
                try:
                    dH = float(parts[2])
                    dS = float(parts[3]) if len(parts) > 3 else 0.0
                    dG = float(parts[4]) if len(parts) > 4 else 0.0
                except ValueError:
                    continue
                if block == "NN":
                    p.nn_dH[key] = dH
                    p.nn_dS[key] = dS
                    p.nn_dG37[key] = dG
                elif block == "INIT":
                    p.init_dH, p.init_dS = dH, dS
                elif block == "TERM_AT":
                    p.term_at_dH, p.term_at_dS = dH, dS
                elif block == "SYM":
                    p.sym_dS = dS
        return p

    def save_to_file(self, path):
        with open(path, "w", encoding="utf-8") as f:
            f.write("# Thermodynamic parameters for DNA/DNA NN model\n")
            f.write(f"# Source: {self.source}\n")
            f.write("# block<TAB>key<TAB>dH(kcal/mol)<TAB>dS(cal/mol/K)<TAB>dG37(kcal/mol)\n")
            f.write("# NN key: XY/ZW  (XY = top 5'->3', ZW = bottom 3'->5')\n")
            f.write("block\tkey\tdH\tdS\tdG37\n")
            for key in sorted(self.nn_dH.keys()):
                f.write(f"NN\t{key}\t{self.nn_dH[key]}\t"
                        f"{self.nn_dS.get(key, 0.0)}\t"
                        f"{self.nn_dG37.get(key, 0.0)}\n")
            f.write(f"INIT\tinit\t{self.init_dH}\t{self.init_dS}\t0.0\n")
            f.write(f"TERM_AT\tterm_at\t{self.term_at_dH}\t{self.term_at_dS}\t0.0\n")
            f.write(f"SYM\tsymmetry\t0.0\t{self.sym_dS}\t0.0\n")

    def lookup(self, dinuc: str):
        """Look up NN pair for top 5'->3' dinucleotide, with symmetry fallback."""
        bottom = complement(dinuc)
        key = f"{dinuc}/{bottom}"
        if key in self.nn_dH:
            return self.nn_dH[key], self.nn_dS[key]
        # reverse symmetry: XY/ZW <-> rev(ZW)/rev(XY)
        alt = f"{bottom[::-1]}/{dinuc[::-1]}"
        if alt in self.nn_dH:
            return self.nn_dH[alt], self.nn_dS[alt]
        raise ValueError(f"NN pair {key} (or {alt}) not found in table")


# ==================== Salt-correction parameters ====================
@dataclass
class SaltParams:
    dkNa0: float = 1.0
    dkMg0: float = 2.0
    LEndSs: float = 1.0
    dLGC_ss: float = 0.1
    KNa_ss: float = 10.0
    KMg_ss: float = 700.0
    dnNa0: float = 1.0
    dnMg0: float = 2.0
    LEndDs: float = 1.0
    dLGC_ds: float = 0.06
    KNa_ds: float = 15.0
    KMg_ds: float = 2000.0
    dL_DEG: float = 1.0
    dL_p: float = 1.0

    @classmethod
    def from_file(cls, path) -> "SaltParams":
        p = cls()
        with open(path, "r", encoding="utf-8") as f:
            for raw in f:
                line = raw.strip()
                if not line or line.startswith("#"):
                    continue
                if "=" in line:
                    name, val = line.split("=", 1)
                    name = name.strip()
                    try:
                        v = float(val.strip())
                    except ValueError:
                        continue
                    if hasattr(p, name):
                        setattr(p, name, v)
        return p

    def save_to_file(self, path):
        with open(path, "w", encoding="utf-8") as f:
            f.write("# Salt-correction parameters (optimized model)\n")
            f.write("# Format: name = value\n")
            for name in ("dkNa0", "dkMg0", "LEndSs", "dLGC_ss",
                         "KNa_ss", "KMg_ss",
                         "dnNa0", "dnMg0", "LEndDs", "dLGC_ds",
                         "KNa_ds", "KMg_ds",
                         "dL_DEG", "dL_p"):
                f.write(f"{name} = {getattr(self, name)}\n")


# ==================== NN calculation ====================
def compute_nn(seq: str, nn: NNParam):
    seq = seq.upper()
    n = len(seq)
    is_sc = is_self_complementary(seq)

    dH = nn.init_dH
    dS = nn.init_dS
    for i in range(n - 1):
        dH_i, dS_i = nn.lookup(seq[i:i+2])
        dH += dH_i
        dS += dS_i

    # Terminal AT penalty (per end that is A or T)
    n_at = int(seq[0] in "AT") + int(seq[-1] in "AT")
    dH += n_at * nn.term_at_dH
    dS += n_at * nn.term_at_dS

    # Symmetry correction for self-complementary
    if is_sc:
        dS += nn.sym_dS

    x = 1 if is_sc else 4
    return dH, dS, is_sc, x


def tm_from_dH_dS(dH_kcal: float, dS_cal: float, CT: float, x: int) -> float:
    if CT <= 0 or dH_kcal >= 0:
        return float("nan")
    denom = dS_cal + R * math.log(CT / x)
    if denom >= 0:
        return float("nan")
    return dH_kcal * 1000.0 / denom - KELVIN


# ==================== Salt model ====================
def effective_lengths(seq: str, sp: SaltParams):
    n = len(seq)
    gc = gc_content(seq)
    Lds = 2.0 * n * (1.0 + gc * sp.dLGC_ds) + sp.LEndDs
    Lss = 1.0 * n * (1.0 + gc * sp.dLGC_ss) + sp.LEndSs
    return max(Lds, 1.0), max(Lss, 1.0)


def compute_ks(Lds: float, Lss1: float, Lss2: float,
               Na: float, Mg: float, sp: SaltParams) -> float:
    Lds_i = min(int(round(Lds)), MAX_N)
    Lss1_i = min(int(round(Lss1)), MAX_N)
    Lss2_i = min(int(round(Lss2)), MAX_N)

    Z_ds = 0.0
    Z_ss1 = 0.0
    Z_ss2 = 0.0

    if Mg > 1e-10:
        KMg_ds_Mg = sp.KMg_ds * Mg
        KMg_ss_Mg = sp.KMg_ss * Mg
        KNa_ds_Na = sp.KNa_ds * Na
        KNa_ss_Na = sp.KNa_ss * Na

        # ds
        dnMg = max(sp.dnMg0, 1e-10)
        dnNa = max(sp.dnNa0, 1e-10)
        for M in range(int(Lds_i / dnMg) + 1):
            rem = Lds_i - M * dnMg
            idx1 = int(Lds_i - dnMg * M + M)
            c1 = comb(idx1, M)
            kt_Mg = KMg_ds_Mg ** M
            for n in range(int(rem / dnNa) + 1):
                idx2 = int(rem - dnNa * n + n)
                Z_ds += c1 * comb(idx2, n) * kt_Mg * (KNa_ds_Na ** n)

        # ss1, ss2
        dkMg = max(sp.dkMg0, 1e-10)
        dkNa = max(sp.dkNa0, 1e-10)
        for Lss, add in ((Lss1_i, "s1"), (Lss2_i, "s2")):
            ssum = 0.0
            for M in range(int(Lss / dkMg) + 1):
                rem = Lss - M * dkMg
                idx1 = int(Lss - dkMg * M + M)
                c1 = comb(idx1, M)
                kt_Mg = KMg_ss_Mg ** M
                for n in range(int(rem / dkNa) + 1):
                    idx2 = int(rem - dkNa * n + n)
                    ssum += c1 * comb(idx2, n) * kt_Mg * (KNa_ss_Na ** n)
            if add == "s1":
                Z_ss1 = ssum
            else:
                Z_ss2 = ssum
    else:
        KNa_ds_Na = sp.KNa_ds * Na
        KNa_ss_Na = sp.KNa_ss * Na
        dnNa = max(sp.dnNa0, 1e-10)
        dkNa = max(sp.dkNa0, 1e-10)

        for n in range(int(Lds_i / dnNa) + 1):
            idx = int(Lds_i - dnNa * n + n)
            Z_ds += comb(idx, n) * (KNa_ds_Na ** n)

        for Lss, which in ((Lss1_i, 1), (Lss2_i, 2)):
            ssum = 0.0
            for n in range(int(Lss / dkNa) + 1):
                idx = int(Lss - dkNa * n + n)
                ssum += comb(idx, n) * (KNa_ss_Na ** n)
            if which == 1:
                Z_ss1 = ssum
            else:
                Z_ss2 = ssum

    denom = Z_ss1 * Z_ss2
    if denom <= 0 or not math.isfinite(denom):
        return 1.0
    return Z_ds / denom


# ==================== Full calculation ====================
@dataclass
class TmResult:
    name: str
    sequence: str
    is_self_comp: bool
    gc: float
    length: int
    CT: float
    Na: float
    Mg: float
    dH_std: float
    dS_std: float
    dG37_std: float
    Tm_std: float
    dS_salt: float
    dG37_salt: float
    Tm_salt: float
    KS_cond: float
    KS_ref: float


def calculate_duplex(name: str, seq: str, CT: float, Na: float, Mg: float,
                     nn: NNParam, sp: SaltParams) -> TmResult:
    seq = seq.upper()
    n = len(seq)
    gc = gc_content(seq)

    dH, dS_std, is_sc, x = compute_nn(seq, nn)

    Tm_std = tm_from_dH_dS(dH, dS_std, CT, x)
    dG37_std = dH - T37 * dS_std / 1000.0

    Lds, Lss = effective_lengths(seq, sp)
    KS_ref = compute_ks(Lds, Lss, Lss, 1.0, 0.0, sp)
    KS_cond = compute_ks(Lds, Lss, Lss, Na, Mg, sp)

    if KS_ref > EPS and KS_cond > EPS:
        dS_salt = dS_std + R * (math.log(KS_cond) - math.log(KS_ref))
    else:
        dS_salt = dS_std

    dG37_salt = dH - T37 * dS_salt / 1000.0
    Tm_salt = tm_from_dH_dS(dH, dS_salt, CT, x)

    return TmResult(name, seq, is_sc, gc, n, CT, Na, Mg,
                    dH, dS_std, dG37_std, Tm_std,
                    dS_salt, dG37_salt, Tm_salt, KS_cond, KS_ref)


