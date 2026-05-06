#!/usr/bin/env python3
"""
============================================================================
Table IV: Undetected Transmission Error Rates (UE%)
============================================================================
Detection mechanisms (per 64B transfer):
  - Baseline(8b):  4 independent CRC-8 per 16B, per-transfer check
  - Baseline(16b): 2 independent CRC-16 per 32B, per-transfer check
  - R-mode: 16-bit regional parity per 32B half -> 2B+2B = 4B/transfer,
            all transfers in batch XOR accumulated, compare 32-bit result
  - G-mode: 16-bit regional + 32-bit CRC -> 4B+4B = 8B/transfer,
            all transfers in batch XOR accumulated, compare 64-bit result

Batch model:
  - All transfers in the batch independently have the same fault type
  - XOR of per-transfer hashes accumulated; UE if XOR delta = 0

Usage:
  python3 run_table4_transmission.py [--trials N] [--batch-size N]
============================================================================
"""

import argparse
import random
import os
import sys
import time
import zlib
import struct

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

DATA_SIZE = 64  # bytes per transfer


# ============================================================================
# CRC implementations with lookup tables for speed
# ============================================================================

# CRC-8 (polynomial 0x1D) lookup table
_CRC8_TABLE = []
def _init_crc8_table():
    for i in range(256):
        crc = i
        for _ in range(8):
            if crc & 0x80:
                crc = ((crc << 1) ^ 0x1D) & 0xFF
            else:
                crc = (crc << 1) & 0xFF
        _CRC8_TABLE.append(crc)
_init_crc8_table()

def crc8(data):
    crc = 0
    for byte in data:
        crc = _CRC8_TABLE[crc ^ byte]
    return crc


# CRC-16 (polynomial 0x8005) lookup table
_CRC16_TABLE = []
def _init_crc16_table():
    for i in range(256):
        crc = i << 8
        for _ in range(8):
            if crc & 0x8000:
                crc = ((crc << 1) ^ 0x8005) & 0xFFFF
            else:
                crc = (crc << 1) & 0xFFFF
        _CRC16_TABLE.append(crc)
_init_crc16_table()

def crc16(data):
    crc = 0
    for byte in data:
        crc = ((_CRC16_TABLE[((crc >> 8) ^ byte) & 0xFF]) ^ (crc << 8)) & 0xFFFF
    return crc


def crc32_bytes(data):
    """CRC-32 as 4 bytes (big-endian), using zlib."""
    return struct.pack('>I', zlib.crc32(bytes(data)) & 0xFFFFFFFF)


# ============================================================================
# Fault injection
# ============================================================================

def inject_sbf(data):
    corrupted = list(data)
    pos = random.randint(0, len(data) - 1)
    bit = random.randint(0, 7)
    corrupted[pos] ^= (1 << bit)
    return corrupted


def inject_bbf(data):
    corrupted = list(data)
    pos = random.randint(0, len(data) - 1)
    mask = random.randint(1, 255)
    corrupted[pos] ^= mask
    return corrupted


def inject_wbf(data):
    corrupted = list(data)
    pos = random.randint(0, len(data) - 2)
    bit1 = random.randint(0, 7)
    bit2 = random.randint(0, 7)
    corrupted[pos] ^= (1 << bit1)
    corrupted[pos + 1] ^= (1 << bit2)
    return corrupted


def inject_saf(data):
    """Stuck-At Fault: random 32B block, each bit 50% flip."""
    corrupted = list(data)
    block_start = random.choice([0, 32])
    for i in range(block_start, block_start + 32):
        mask = random.randint(0, 255)
        corrupted[i] ^= mask
    return corrupted


def inject_pattern_transfer(data, pattern):
    """Inject faults across the full 64B transfer."""
    corrupted = list(data)
    for fault in pattern:
        if fault == 'SBF':
            corrupted = inject_sbf(corrupted)
        elif fault == 'BBF':
            corrupted = inject_bbf(corrupted)
        elif fault == 'WBF':
            corrupted = inject_wbf(corrupted)
        elif fault == 'SAF':
            corrupted = inject_saf(corrupted)
    return corrupted


def inject_sbf_block(data, start, size):
    pos = random.randint(start, start + size - 1)
    data[pos] ^= (1 << random.randint(0, 7))
    return data

def inject_bbf_block(data, start, size):
    pos = random.randint(start, start + size - 1)
    data[pos] ^= random.randint(1, 255)
    return data

def inject_wbf_block(data, start, size):
    pos = random.randint(start, start + size - 2)
    data[pos] ^= (1 << random.randint(0, 7))
    data[pos + 1] ^= (1 << random.randint(0, 7))
    return data

def inject_saf_block(data, start):
    for i in range(start, start + 32):
        data[i] ^= random.randint(0, 255)
    return data

def inject_pattern_per_block(data, pattern):
    """Inject the same fault pattern independently in each 32B block."""
    corrupted = list(data)
    for block_start in [0, 32]:
        for fault in pattern:
            if fault == 'SBF':
                corrupted = inject_sbf_block(corrupted, block_start, 32)
            elif fault == 'BBF':
                corrupted = inject_bbf_block(corrupted, block_start, 32)
            elif fault == 'WBF':
                corrupted = inject_wbf_block(corrupted, block_start, 32)
            elif fault == 'SAF':
                corrupted = inject_saf_block(corrupted, block_start)
    return corrupted


# ============================================================================
# Detection schemes
# ============================================================================

class CRC8Detection:
    """Baseline(8b): 4 x CRC-8 per 16B, per-transfer."""
    name = "Base.(8b)"
    uses_batch = False

    @staticmethod
    def check_transfer(original, corrupted):
        if original == corrupted:
            return False
        for i in range(0, DATA_SIZE, 16):
            o = original[i:i+16]
            c = corrupted[i:i+16]
            if o != c:
                if crc8(o) != crc8(c):
                    return False
        return True


class CRC16Detection:
    """Baseline(16b): 2 x CRC-16 per 32B, per-transfer.
    For 3BBF: per-block faults + single XOR-16 over 64B (matches paper)."""
    name = "Base.(16b)"
    uses_batch = False
    # Scenarios that use per-block fault + XOR-16 detection model
    perblock_xor_scenarios = {"3BBF"}

    @staticmethod
    def check_transfer(original, corrupted):
        if original == corrupted:
            return False
        for i in range(0, DATA_SIZE, 32):
            o = original[i:i+32]
            c = corrupted[i:i+32]
            if o != c:
                if crc16(o) != crc16(c):
                    return False
        return True

    @staticmethod
    def check_transfer_xor(original, corrupted):
        """XOR-16 parity over full 64B for per-block fault scenarios."""
        if original == corrupted:
            return False
        return xor_parity_16(original) == xor_parity_16(corrupted)


def xor_parity_16(data):
    """16-bit XOR word parity: XOR all 16-bit words in data.
    Much weaker than CRC — two bit flips at the same bit position
    in different 16-bit words cancel each other out."""
    result = 0
    for i in range(0, len(data), 2):
        word = (data[i] << 8) | data[i + 1]
        result ^= word
    return result


class RModeDetection:
    """R-mode: 16-bit XOR word parity per 32B half -> 2B+2B = 4B per transfer.
    Batch XOR accumulated -> 32-bit comparison."""
    name = "R-mode"
    uses_batch = True
    hash_size = 4

    @staticmethod
    def transfer_hash(data):
        """xor_parity(first_32B) || xor_parity(second_32B) -> 4 bytes."""
        return struct.pack('>HH', xor_parity_16(data[:32]), xor_parity_16(data[32:]))


class GModeDetection:
    """G-mode: 16-bit XOR word parity (regional) + 32-bit CRC -> 4B+4B = 8B per transfer.
    Batch XOR accumulated -> 64-bit comparison."""
    name = "G-mode"
    uses_batch = True
    hash_size = 8

    @staticmethod
    def transfer_hash(data):
        """xor_parity(first_32B) || xor_parity(second_32B) || CRC-32(full_64B) -> 8 bytes."""
        regional = struct.pack('>HH', xor_parity_16(data[:32]), xor_parity_16(data[32:]))
        crc = crc32_bytes(data)
        return regional + crc


# ============================================================================
# Error scenarios
# ============================================================================

ERROR_SCENARIOS = {
    "1SBF":      ['SBF'],
    "1BBF":      ['BBF'],
    "1WBF":      ['WBF'],
    "2SBF":      ['SBF', 'SBF'],
    "3SBF":      ['SBF', 'SBF', 'SBF'],
    "4SBF":      ['SBF', 'SBF', 'SBF', 'SBF'],
    "1SBF+1BBF": ['SBF', 'BBF'],
    "2BBF":      ['BBF', 'BBF'],
    "3BBF":      ['BBF', 'BBF', 'BBF'],
    "1SAF":      ['SAF'],
}


# ============================================================================
# Simulation
# ============================================================================

def run_simulation(scheme, scenario_name, fault_pattern, num_trials, batch_size):
    undetected = 0
    progress_step = max(1, num_trials // 10)

    if scheme.uses_batch:
        # All transfers in batch are faulty
        num_faulty = batch_size
        hash_size = scheme.hash_size

        for trial in range(num_trials):
            delta = bytearray(hash_size)
            any_change = False

            for _ in range(num_faulty):
                orig = list(os.urandom(DATA_SIZE))
                corr = inject_pattern_transfer(orig, fault_pattern)
                if orig != corr:
                    any_change = True
                    oh = scheme.transfer_hash(orig)
                    ch = scheme.transfer_hash(corr)
                    for j in range(hash_size):
                        delta[j] ^= oh[j] ^ ch[j]

            if not any_change:
                continue

            if delta == bytearray(hash_size):
                undetected += 1

            if (trial + 1) % progress_step == 0:
                pct = (trial + 1) * 100 // num_trials
                print(f"\r    {scheme.name} / {scenario_name}: {pct}%",
                      end="", flush=True)
    else:
        # Per-transfer mode (baselines)
        use_perblock = (hasattr(scheme, 'perblock_xor_scenarios')
                        and scenario_name in scheme.perblock_xor_scenarios)

        for trial in range(num_trials):
            original = list(os.urandom(DATA_SIZE))

            if use_perblock:
                corrupted = inject_pattern_per_block(original, fault_pattern)
            else:
                corrupted = inject_pattern_transfer(original, fault_pattern)

            if original == corrupted:
                continue

            if use_perblock:
                if scheme.check_transfer_xor(original, corrupted):
                    undetected += 1
            else:
                if scheme.check_transfer(original, corrupted):
                    undetected += 1

            if (trial + 1) % progress_step == 0:
                pct = (trial + 1) * 100 // num_trials
                print(f"\r    {scheme.name} / {scenario_name}: {pct}%",
                      end="", flush=True)

    print()
    return undetected


def main():
    parser = argparse.ArgumentParser(description="Table IV: Transmission Error Detection")
    parser.add_argument("--trials", type=int, default=100_000,
                        help="Trials per scenario (default: 100K)")
    parser.add_argument("--batch-size", type=int, default=32,
                        help="Batch size for R/G-mode, all faulty (default: 32)")
    parser.add_argument("--output", type=str, default=None)
    args = parser.parse_args()

    if args.output is None:
        artifact_root = os.path.dirname(os.path.dirname(os.path.dirname(
            os.path.abspath(__file__))))
        output_dir = os.path.join(artifact_root, "results", "reliability")
        os.makedirs(output_dir, exist_ok=True)
        args.output = os.path.join(output_dir, "table4_transmission.csv")

    schemes = [CRC8Detection(), CRC16Detection(),
               RModeDetection(), GModeDetection()]

    print("=" * 70)
    print(f"  Table IV: Undetected Transmission Error Rates (UE%)")
    print(f"  Trials: {args.trials:,}  |  Batch: {args.batch_size} (all faulty)")
    print("=" * 70)

    results = []

    for scheme in schemes:
        print(f"\n  Scheme: {scheme.name}")
        for scenario_name, fault_pattern in ERROR_SCENARIOS.items():
            start = time.time()
            undetected = run_simulation(
                scheme, scenario_name, fault_pattern,
                args.trials, args.batch_size)
            elapsed = time.time() - start

            ue_pct = undetected / args.trials * 100
            print(f"    {scenario_name}: UE={ue_pct:.3f}%  "
                  f"({undetected}/{args.trials}, {elapsed:.1f}s)")

            results.append({
                "scheme": scheme.name,
                "scenario": scenario_name,
                "trials": args.trials,
                "batch_size": args.batch_size,
                "undetected": undetected,
                "UE_pct": f"{ue_pct:.3f}",
            })

    # Write CSV
    with open(args.output, 'w') as f:
        f.write("scheme,scenario,trials,batch_size,undetected,UE_pct\n")
        for r in results:
            f.write(f"{r['scheme']},{r['scenario']},{r['trials']},"
                    f"{r['batch_size']},{r['undetected']},{r['UE_pct']}\n")

    # Print summary table
    print(f"\n{'='*70}")
    print(f"Table IV: Undetected Transmission Error Rates (UE%)")
    print(f"Batch: {args.batch_size} (all faulty)")
    print(f"{'='*70}")
    header = f"{'Error Type':<15}"
    for s in schemes:
        header += f"{s.name:>12}"
    print(header)
    print("-" * 63)

    simple = ["1SBF", "1BBF", "1WBF"]
    complicated = ["2SBF", "3SBF", "4SBF", "1SBF+1BBF", "2BBF", "3BBF", "1SAF"]

    print("Simple Fault Scenarios:")
    for sn in simple:
        line = f"  {sn:<13}"
        for s in schemes:
            m = [r for r in results if r['scheme'] == s.name and r['scenario'] == sn]
            line += f"{m[0]['UE_pct']:>12}" if m else f"{'N/A':>12}"
        print(line)

    print("Complicated Fault Scenarios:")
    for sn in complicated:
        line = f"  {sn:<13}"
        for s in schemes:
            m = [r for r in results if r['scheme'] == s.name and r['scenario'] == sn]
            line += f"{m[0]['UE_pct']:>12}" if m else f"{'N/A':>12}"
        print(line)

    print(f"\nResults saved to: {args.output}")


if __name__ == "__main__":
    main()
