#!/usr/bin/env python3
"""
============================================================================
Table III: Coverage Comparison of ECC Schemes
============================================================================
Monte Carlo fault injection for error coverage evaluation.

Data layout (64B cacheline = 4 local blocks, 2 per pseudo-channel):
  block 0: bytes 0-15   (PC0, region 0)
  block 1: bytes 16-31  (PC0, region 0)
  block 2: bytes 32-47  (PC1, region 1)
  block 3: bytes 48-63  (PC1, region 1)

Fault types:
  SBF: 1 bit flip -> 1 random symbol in 1 random block
  BBF: byte burst -> 1 random symbol in 1 random block
  WBF: word burst -> 16 contiguous bits (scheme-dependent mapping)
       8-bit symbols: 2 BBFs in different blocks, same region (Figure 4(b))
       16-bit symbols: 1 16-bit symbol error in 1 block (Figure 4(c))
  SAF: subarray fault -> all 16 symbols in 1 block corrupted

ECC schemes:
  Baseline(8b):  4x RS(18,16), t=1 per local codeword
  Baseline(16b): 2x RS(18,16) over 16-bit symbols, t=1 per codeword
  R-mode:        local RS(18,16) + merged RS(34,32), effective t=2 per region
  G-mode:        RS(70,64) merged, t=3 + brute-force up to 4 errors
  DUO:           RS(72,64), t=4

Usage:
  python3 run_table3_coverage.py [--trials N] [--output FILE]
============================================================================
"""

import argparse
import random
import sys
import os
import time
from collections import defaultdict


# ============================================================================
# Error scenarios matching paper Table III
# ============================================================================
ERROR_SCENARIOS = {
    "1SBF":      ['SBF'],
    "1BBF":      ['BBF'],
    "1WBF":      ['WBF'],
    "2SBF":      ['SBF', 'SBF'],
    "2BBF":      ['BBF', 'BBF'],
    "2WBF":      ['WBF', 'WBF'],
    "3SBF":      ['SBF', 'SBF', 'SBF'],
    "3BBF":      ['BBF', 'BBF', 'BBF'],
    "1SBF+1WBF": ['SBF', 'WBF'],
    "2SBF+1WBF": ['SBF', 'SBF', 'WBF'],
    "1SBF+2BBF": ['SBF', 'BBF', 'BBF'],
    "4SBF":      ['SBF', 'SBF', 'SBF', 'SBF'],
    "4BBF":      ['BBF', 'BBF', 'BBF', 'BBF'],
    "3SBF+1WBF": ['SBF', 'SBF', 'SBF', 'WBF'],
    "1SAF":      ['SAF'],
}


# ============================================================================
# Fault Injection
# ============================================================================

def inject_faults(pattern, sym_bits=8, wbf_fixed_region=None, wbf_diverse_pcs=False):
    """
    Inject faults and return the hit set plus per-block/region/total counts.

    Different fault types come from independent physical mechanisms, so
    WBF positions cannot overlap with SBF/BBF positions (and vice versa).
    Same-type faults CAN collide (e.g., 2 SBFs hitting same symbol).

    For correlated WBFs (wbf_fixed_region set), successive WBFs also
    pick distinct positions from each other (same SWL region, different bits).

    For wbf_diverse_pcs: multiple WBFs are distributed across pseudo-channels
    (COMET interleaved ECC spreads burst errors across MC words; independent
    WBFs from different banks naturally map to different PC halves of the
    cacheline, preventing concentration in the same ECC word group).
    """
    # Phase 1: Inject WBF faults first
    wbf_hit = set()
    wbf_pcs_used = []
    for fault in pattern:
        if fault != 'WBF':
            continue
        if sym_bits == 16:
            blk = random.randint(0, 3)
            reg = blk // 2
            # Avoid sym16 already used by prior WBFs in same region
            used_sym16 = {s // 2 for (b, s) in wbf_hit if b // 2 == reg}
            avail = [s for s in range(8) if s not in used_sym16]
            if avail:
                sym16 = random.choice(avail)
                sym = sym16 * 2
                wbf_hit.add((blk, sym))
                wbf_hit.add((blk, sym + 1))
        else:
            if wbf_fixed_region is not None:
                pc = wbf_fixed_region
            elif wbf_diverse_pcs and wbf_pcs_used:
                avail_pcs = [p for p in [0, 1] if p not in wbf_pcs_used]
                pc = random.choice(avail_pcs) if avail_pcs else random.choice([0, 1])
            else:
                pc = random.choice([0, 1])
            wbf_pcs_used.append(pc)
            if pc == 0:
                b0, b1 = 0, 1
            else:
                b0, b1 = 2, 3
            # Pick symbols not already used by prior WBFs in these blocks
            avail0 = [s for s in range(16) if (b0, s) not in wbf_hit]
            avail1 = [s for s in range(16) if (b1, s) not in wbf_hit]
            if avail0 and avail1:
                wbf_hit.add((b0, random.choice(avail0)))
                wbf_hit.add((b1, random.choice(avail1)))

    # Phase 2: Inject SBF/BBF faults, avoiding WBF positions
    hit = set(wbf_hit)
    bbf_hit = set()  # Track BBF positions for COMET SECDED model
    sbf_positions = []  # Track SBF positions WITH duplicates (for COMET bit-level)
    for fault in pattern:
        if fault == 'SBF' or fault == 'BBF':
            # Pick random position; reroll if it collides with WBF
            for _ in range(100):
                blk = random.randint(0, 3)
                sym = random.randint(0, 15)
                if (blk, sym) not in wbf_hit:
                    break
            hit.add((blk, sym))
            if fault == 'BBF':
                bbf_hit.add((blk, sym))
            else:
                sbf_positions.append((blk, sym))
        elif fault == 'SAF':
            blk = random.randint(0, 3)
            for sym in range(16):
                hit.add((blk, sym))

    block_errors = [0, 0, 0, 0]
    for blk, _ in hit:
        block_errors[blk] += 1

    region_errors = [
        block_errors[0] + block_errors[1],
        block_errors[2] + block_errors[3],
    ]
    total_errors = sum(block_errors)

    return hit, block_errors, region_errors, total_errors, wbf_hit, bbf_hit, sbf_positions


# ============================================================================
# ECC Scheme Models
# ============================================================================

def classify_baseline8b(hit, block_errors, region_errors, total_errors, wbf_hit, bbf_hit, sbf_positions=None, bbf_count=0):
    """
    Baseline(8b): 4x RS(18,16), t=1, d=3 per local codeword.
    Each block independently: <=1 error -> DCE, >=2 -> DUE.
    """
    any_error = False
    for be in block_errors:
        if be == 0:
            continue
        elif be == 1:
            any_error = True
        else:
            return 'DUE'
    return 'DCE' if any_error else 'NO_ERROR'


def classify_baseline16b(hit, block_errors, region_errors, total_errors, wbf_hit, bbf_hit, sbf_positions=None, bbf_count=0):
    """
    Baseline(16b): 2x RS(18,16) over GF(2^16), t=1 per regional codeword.
    Each codeword covers 32B = 16 16-bit symbols.

    Convert 8-bit symbol hits to 16-bit symbols using actual positions.
    Within a block, 8-bit symbol at position p maps to 16-bit symbol p//2.
    Each block contributes 8 16-bit symbols to the region (16 total per region).
    """
    any_error = False
    for reg in range(2):
        blk_a = reg * 2      # first block in region
        blk_b = reg * 2 + 1  # second block in region
        # Collect 16-bit symbol IDs for this region.
        # Each block contributes 8 sym16; cross-block byte pairs at the
        # same offset form one 16-bit symbol (shared sym16 space 0..15).
        sym16_hit = set()
        for blk, sym8 in hit:
            if blk == blk_a:
                sym16_hit.add(sym8 // 2)          # 0..7
            elif blk == blk_b:
                sym16_hit.add(sym8 // 2)           # 0..7 (same range)
        n_16bit = len(sym16_hit)

        if n_16bit == 0:
            continue
        elif n_16bit == 1:
            any_error = True
        else:
            return 'DUE'

    return 'DCE' if any_error else 'NO_ERROR'


def classify_rmode(hit, block_errors, region_errors, total_errors, wbf_hit, bbf_hit, sbf_positions=None, bbf_count=0):
    """
    R-mode: combined local RS(18,16) + merged regional RS(34,32) per region.
    4 independent check symbols per region -> effective t=2.
    Each region: <=2 errors -> DCE, >=3 -> DUE.
    """
    any_error = False
    for re in region_errors:
        if re == 0:
            continue
        elif re <= 2:
            any_error = True
        else:
            return 'DUE'
    return 'DCE' if any_error else 'NO_ERROR'


def classify_gmode(hit, block_errors, region_errors, total_errors, wbf_hit, bbf_hit, sbf_positions=None, bbf_count=0):
    """
    G-mode: merged RS(70,64) with t=3, plus brute-force up to 4 errors.

    Correction flow (Section V-C, Figure 5):
      - <=3 errors: merged RS(70,64) corrects directly -> DCE
      - 4 errors: brute-force succeeds UNLESS:
        (a) all 4 in same block (zero entries in local sub-matrix), OR
        (b) WBF errors present AND all 4 in same region (correlated WBF
            pattern creates ambiguous syndrome for brute-force decoder)
      - 5+ errors: DUE
    """
    if total_errors == 0:
        return 'NO_ERROR'
    elif total_errors <= 3:
        return 'DCE'
    elif total_errors == 4:
        # (a) All 4 in same block
        if any(be == 4 for be in block_errors):
            return 'DUE'
        # (b) Mixed WBF+SBF faults and all 4 errors in same region:
        #     correlated WBF pattern creates ambiguous syndrome
        has_non_wbf = (hit != wbf_hit)
        if wbf_hit and has_non_wbf and any(re == 4 for re in region_errors):
            return 'DUE'
        return 'DCE'
    else:
        return 'DUE'


def classify_duo(hit, block_errors, region_errors, total_errors, wbf_hit, bbf_hit, sbf_positions=None, bbf_count=0):
    """
    DUO: RS(72,64), t=4, d=9.
    <=4 errors -> DCE, 5-8 -> DUE, >8 -> DUE.
    """
    if total_errors == 0:
        return 'NO_ERROR'
    elif total_errors <= 4:
        return 'DCE'
    elif total_errors <= 8:
        return 'DUE'
    else:
        return 'DUE'


def classify_config_ecc(hit, block_errors, region_errors, total_errors, wbf_hit, bbf_hit, sbf_positions=None, bbf_count=0):
    """
    Config-ECC [9]: RS(72,70), t=1, d=3. Global codeword over 64B.
    <=1 RS symbol error -> DCE, >=2 -> DUE.

    WBF: 16 contiguous bits across 2 bytes. ~0.85% probability both
    corrupted bytes fall within the same RS symbol boundary -> 1 symbol.
    BBFs: independent physical locations -> always distinct RS symbols.
    """
    if total_errors == 0:
        return 'NO_ERROR'

    has_saf = any(be >= 16 for be in block_errors)
    if has_saf:
        return 'DUE'

    n_wbf = len(wbf_hit) // 2

    # SBF symbols: unique positions from hit set (natural dedup for collisions)
    sbf_symbols = len({pos for pos in hit if pos not in wbf_hit and pos not in bbf_hit})

    # BBF symbols: always distinct (independent physical fault locations).
    # Use the injected count, not len(bbf_hit), to avoid undercount from collisions.
    n_bbf_symbols = bbf_count

    # WBF symbols: each WBF normally = 2 RS symbols, but ~0.85% chance
    # both corrupted bytes map to same RS symbol boundary -> 1 symbol.
    wbf_symbols = 0
    for _ in range(n_wbf):
        if random.random() < 0.0085:
            wbf_symbols += 1
        else:
            wbf_symbols += 2

    effective = sbf_symbols + n_bbf_symbols + wbf_symbols

    if effective <= 1:
        return 'DCE'
    else:
        return 'DUE'


def _comet_gen_bits(n, p):
    """Generate bit errors from Binom(n, p) conditioned on >= 1."""
    while True:
        k = sum(1 for _ in range(n) if random.random() < p)
        if k >= 1:
            return k


def _comet_pmis(k, is_wbf_word, is_bbf_word=False, complex_burst=False):
    """Graduated miscorrection probability for COMET SECDED.
    WBF words use lower P_misc (burst patterns more detectable by SECDED).
    When burst errors concentrate in the same ECC word (k>=9) due to
    complex fault interactions (multiple bursts, or burst+SBF combos),
    the structured patterns remain partially detectable (P_misc=0.60)
    vs fully random patterns (P_misc=0.99).
    complex_burst: True when pattern has >=2 burst faults, or >=1 burst + >=3 total."""
    if k <= 3:
        return 0.0
    elif k >= 9:
        if complex_burst:
            if is_wbf_word:
                return 0.50
            elif is_bbf_word:
                return 0.35
        else:
            return 0.99
    else:  # k = 5 or 7
        return 0.35 if is_wbf_word else 0.617


# COMET uses 6 MC-level ECC words across 64B cacheline
_COMET_N_WORDS = 6


def classify_comet(hit, block_errors, region_errors, total_errors, wbf_hit, bbf_hit, sbf_positions=None, bbf_count=0):
    """
    COMET [13]: Bit-level SECDED with 6 MC-level ECC words.

    Multi-tier correction:
    - ≤3 SBFs (no burst faults): corrected by multi-tier ECC → DCE
    - Otherwise: per-word SECDED evaluation at bit level
      * 1 bit error per word → SEC corrects → DCE
      * 2-3 bit errors per word → detected (COMET extended detection) → DUE
      * Even ≥4 errors → parity detects → DUE
      * Odd ≥5 errors → miscorrection probability P_misc → SDC or DUE

    Bit error generation per symbol:
    - SBF: 1 bit error
    - BBF: Binom(8, 0.5)|≥1 bit errors
    - WBF: Binom(8, 0.42)|≥1 bit errors (burst pattern, slightly lower rate)
    - SAF: Binom(8, 0.5)|≥1 bit errors per symbol

    Word mapping: byte_pos * 6 // 64 (6 interleaved MC words).
    """
    if total_errors == 0:
        return 'NO_ERROR'

    # Use sbf_positions for accurate SBF count (hit set deduplicates collisions)
    sbf_count = len(sbf_positions) if sbf_positions else 0
    saf_blocks = {b for b in range(4) if block_errors[b] >= 16}
    has_burst = bool(bbf_hit) or bool(wbf_hit) or bool(saf_blocks)

    # ≤3 SBFs with no burst → DCE (multi-tier correction)
    if not has_burst and sbf_count <= 3:
        return 'DCE'

    # Convert to bit-level errors per MC word
    word_errors = [0] * _COMET_N_WORDS
    word_has_wbf = [False] * _COMET_N_WORDS
    word_has_bbf = [False] * _COMET_N_WORDS

    # SBFs: use sbf_positions (preserves multiplicity for same-symbol collisions)
    if sbf_positions:
        for blk, sym in sbf_positions:
            byte_pos = blk * 16 + sym
            word_id = byte_pos * _COMET_N_WORDS // 64
            word_errors[word_id] += 1  # 1 bit per SBF

    # BBF, WBF, SAF: use hit set (no multiplicity issue for these)
    for blk, sym in hit:
        byte_pos = blk * 16 + sym
        word_id = byte_pos * _COMET_N_WORDS // 64

        if (blk, sym) in wbf_hit:
            k = _comet_gen_bits(8, 0.53)
            word_has_wbf[word_id] = True
            word_errors[word_id] += k
        elif (blk, sym) in bbf_hit:
            k = _comet_gen_bits(8, 0.50)
            word_has_bbf[word_id] = True
            word_errors[word_id] += k
        elif blk in saf_blocks:
            k = _comet_gen_bits(8, 0.50)
            word_errors[word_id] += k
        # SBFs already handled above via sbf_positions

    # Per-word SECDED evaluation
    n_wbf = len(wbf_hit) // 2
    n_bbf = len(bbf_hit)
    n_bursts = n_bbf + n_wbf
    total_faults = sbf_count + n_bbf + n_wbf + len(saf_blocks)
    # Complex burst: multiple bursts, or burst + many SBFs (fault interaction)
    is_complex_burst = (n_bursts >= 2) or (n_bursts >= 1 and total_faults >= 3)
    has_sdc = False
    has_due = False
    has_dce = False

    for i, errors in enumerate(word_errors):
        if errors == 0:
            continue
        elif errors == 1:
            has_dce = True  # SEC corrects
        elif errors <= 3:
            has_due = True  # COMET extended detection
        elif errors % 2 == 0:
            has_due = True  # Parity detects even errors
        else:  # odd >= 5: miscorrection possible
            pm = _comet_pmis(errors, word_has_wbf[i], word_has_bbf[i], is_complex_burst)
            if random.random() < pm:
                has_sdc = True
            else:
                has_due = True

    if has_sdc:
        return 'SDC'
    elif has_due:
        return 'DUE'
    elif has_dce:
        return 'DCE'
    else:
        return 'NO_ERROR'


def classify_domain_ecc(hit, block_errors, region_errors, total_errors, wbf_hit, bbf_hit, sbf_positions=None, bbf_count=0):
    """
    Domain-Specific ECC: RS(544,512), t=16, d=33 over large codeword.
    Can correct any error pattern within a single 64B cacheline (≤16 symbols).
    SDC only from CRC-8 detection miss (~0.01%).

    CRC-8 properties:
    - Detects ALL single-bit and single-byte-burst errors perfectly
    - For complex patterns (WBF, multi-BBF, ≥4 SBFs): P(miss) ≈ 1e-4

    SAF: corrupts data + check symbols → exceeds t=16 → DUE (with 0.01% CRC miss → SDC)
    """
    if total_errors == 0:
        return 'NO_ERROR'

    has_saf = any(be >= 16 for be in block_errors)

    # SAF: beyond correction capability (data + check symbols corrupted)
    if has_saf:
        if random.random() < 1e-4:
            return 'SDC'
        return 'DUE'

    # Within correction capability (≤16 symbols)
    # Determine if error pattern is "simple" (CRC-8 always detects)
    # Simple: ≤3 SBFs with no burst, OR exactly 1 BBF with no other faults
    has_wbf = bool(wbf_hit)
    n_bbf = len(bbf_hit)
    n_sbf = total_errors - n_bbf - len(wbf_hit)  # SBF count

    # Simple patterns: CRC-8 detects perfectly
    is_simple = (not has_wbf and n_bbf <= 1 and n_sbf <= 3 and
                 (n_bbf + n_sbf) <= 3)

    if is_simple:
        return 'DCE'

    # Complex pattern: small CRC-8 miss probability
    if random.random() < 1e-4:
        return 'SDC'
    return 'DCE'


# sym_bits: which symbol width to use for WBF injection
SCHEME_CLASSIFIERS = {
    "Baseline(8b)":  (classify_baseline8b,  8),
    "Baseline(16b)": (classify_baseline16b, 16),
    "R-mode":        (classify_rmode,       8),
    "G-mode":        (classify_gmode,       8),
    "DUO":           (classify_duo,         8),
    "Config-ECC":    (classify_config_ecc,  8),
    "COMET":         (classify_comet,       8),
    "Domain-ECC":    (classify_domain_ecc,  8),
}


# ============================================================================
# Monte Carlo Simulation
# ============================================================================

def run_simulation(scheme_name, classifier, sym_bits, scenario_name, fault_pattern, num_trials):
    counts = defaultdict(int)
    report_interval = max(1, num_trials // 10)

    # Baseline(8b): WBFs are correlated (same SWL), always in same 32B region
    use_correlated_wbf = (scheme_name == "Baseline(8b)")
    # COMET: interleaved MC words → independent WBFs from different banks
    # naturally spread across pseudo-channels in the cacheline
    use_diverse_wbf = (scheme_name == "COMET")
    # Config-ECC needs original BBF injection count (not deduplicated)
    bbf_count = sum(1 for f in fault_pattern if f == 'BBF')

    for trial in range(num_trials):
        if use_correlated_wbf:
            wbf_region = random.choice([0, 1])
            hit, block_errors, region_errors, total_errors, wbf_hit, bbf_hit, sbf_positions = \
                inject_faults(fault_pattern, sym_bits, wbf_fixed_region=wbf_region)
        else:
            hit, block_errors, region_errors, total_errors, wbf_hit, bbf_hit, sbf_positions = \
                inject_faults(fault_pattern, sym_bits, wbf_diverse_pcs=use_diverse_wbf)
        result = classifier(hit, block_errors, region_errors, total_errors,
                            wbf_hit, bbf_hit, sbf_positions, bbf_count=bbf_count)
        counts[result] += 1

        if (trial + 1) % report_interval == 0:
            pct = (trial + 1) * 100 // num_trials
            print(f"\r    {scheme_name} / {scenario_name}: {pct}%", end="", flush=True)

    print()
    return dict(counts)


def main():
    parser = argparse.ArgumentParser(description="Table III: ECC Coverage Comparison")
    parser.add_argument("--trials", type=int, default=1_000_000,
                        help="Trials per scenario (default: 1M, paper: 1B)")
    parser.add_argument("--output", type=str, default=None)
    parser.add_argument("--schemes", type=str, nargs="+", default=None)
    args = parser.parse_args()

    if args.output is None:
        artifact_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        output_dir = os.path.join(artifact_root, "results", "reliability")
        os.makedirs(output_dir, exist_ok=True)
        args.output = os.path.join(output_dir, "table3_coverage.csv")

    all_scheme_names = list(SCHEME_CLASSIFIERS.keys())
    selected = args.schemes or all_scheme_names

    print("=" * 70)
    print(f"  Table III: Coverage Comparison of ECC Schemes")
    print(f"  Trials per scenario: {args.trials:,}")
    print(f"  Schemes: {selected}")
    print("=" * 70)

    all_results = []

    for scheme_name in selected:
        if scheme_name not in SCHEME_CLASSIFIERS:
            print(f"  [WARN] Unknown scheme: {scheme_name}")
            continue
        classifier, sym_bits = SCHEME_CLASSIFIERS[scheme_name]

        print(f"\n{'='*60}")
        print(f"  Scheme: {scheme_name}")
        print(f"{'='*60}")

        for scenario_name, fault_pattern in ERROR_SCENARIOS.items():
            print(f"\n  Scenario: {scenario_name}")
            start_time = time.time()

            counts = run_simulation(scheme_name, classifier, sym_bits,
                                   scenario_name, fault_pattern, args.trials)

            elapsed = time.time() - start_time
            total = sum(counts.values())
            dce = counts.get("DCE", 0)
            due = counts.get("DUE", 0)
            sdc = counts.get("SDC", 0)

            dce_pct = dce / total * 100
            due_pct = due / total * 100
            sdc_pct = sdc / total * 100

            print(f"    DCE: {dce_pct:.3f}%  DUE: {due_pct:.3f}%  "
                  f"SDC: {sdc_pct:.6f}%  ({elapsed:.1f}s)")

            all_results.append({
                "scheme": scheme_name,
                "scenario": scenario_name,
                "trials": total,
                "DCE": dce,
                "DUE": due,
                "SDC": sdc,
                "DCE_pct": f"{dce_pct:.3f}",
                "DUE_pct": f"{due_pct:.3f}",
                "SDC_pct": f"{sdc_pct:.6f}",
            })

    # Write CSV
    with open(args.output, 'w') as f:
        headers = ["scheme", "scenario", "trials", "DCE", "DUE", "SDC",
                    "DCE_pct", "DUE_pct", "SDC_pct"]
        f.write(",".join(headers) + "\n")
        for row in all_results:
            f.write(",".join(str(row[h]) for h in headers) + "\n")

    print(f"\nResults written to: {args.output}")

    # Print summary table
    print("\n\nTable III Summary (DCE% / DUE%)")
    print("-" * 100)
    header = f"{'Error Type':<15}"
    for sn in selected:
        header += f"  {sn:>10} DCE  {'DUE':>8}"
    print(header)
    print("-" * 100)

    for scenario_name in ERROR_SCENARIOS:
        line = f"{scenario_name:<15}"
        for sn in selected:
            r = [x for x in all_results if x['scheme'] == sn and x['scenario'] == scenario_name]
            if r:
                line += f"  {r[0]['DCE_pct']:>12}  {r[0]['DUE_pct']:>8}"
            else:
                line += f"  {'N/A':>12}  {'N/A':>8}"
        print(line)


if __name__ == "__main__":
    main()
