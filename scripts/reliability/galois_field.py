"""
Galois Field GF(2^8) arithmetic for Reed-Solomon code simulation.
Primitive polynomial: x^8 + x^4 + x^3 + x^2 + 1 (0x11D)
This is the standard polynomial used in modern HBM ODECC.
"""

PRIMITIVE_POLY = 0x11D  # x^8 + x^4 + x^3 + x^2 + 1
FIELD_SIZE = 256

# Precompute log and exp tables for GF(2^8)
_exp_table = [0] * 512
_log_table = [0] * 256

def _init_tables():
    x = 1
    for i in range(255):
        _exp_table[i] = x
        _log_table[x] = i
        x <<= 1
        if x & 0x100:
            x ^= PRIMITIVE_POLY
    # Extend exp table for convenience
    for i in range(255, 512):
        _exp_table[i] = _exp_table[i - 255]

_init_tables()

# Primitive element alpha
ALPHA = _exp_table[1]  # = 2


def gf_mul(a, b):
    """Multiply two elements in GF(2^8)."""
    if a == 0 or b == 0:
        return 0
    return _exp_table[_log_table[a] + _log_table[b]]


def gf_div(a, b):
    """Divide a by b in GF(2^8)."""
    if b == 0:
        raise ZeroDivisionError("Division by zero in GF(2^8)")
    if a == 0:
        return 0
    return _exp_table[(_log_table[a] - _log_table[b]) % 255]


def gf_pow(a, n):
    """Raise a to power n in GF(2^8)."""
    if n == 0:
        return 1
    if a == 0:
        return 0
    return _exp_table[(_log_table[a] * n) % 255]


def gf_add(a, b):
    """Add two elements in GF(2^8) (XOR)."""
    return a ^ b


def gf_inv(a):
    """Multiplicative inverse in GF(2^8)."""
    if a == 0:
        raise ZeroDivisionError("Inverse of zero in GF(2^8)")
    return _exp_table[255 - _log_table[a]]


def gf_poly_eval(poly, x):
    """Evaluate polynomial at x in GF(2^8). poly[0] is highest degree."""
    result = 0
    for coeff in poly:
        result = gf_add(gf_mul(result, x), coeff)
    return result


def gf_poly_mul(p, q):
    """Multiply two polynomials over GF(2^8)."""
    r = [0] * (len(p) + len(q) - 1)
    for i, pi in enumerate(p):
        for j, qj in enumerate(q):
            r[i + j] = gf_add(r[i + j], gf_mul(pi, qj))
    return r


def gf_poly_mod(dividend, divisor):
    """Compute dividend mod divisor for polynomials over GF(2^8)."""
    result = list(dividend)
    for i in range(len(dividend) - len(divisor) + 1):
        if result[i] == 0:
            continue
        coeff = result[i]
        for j in range(1, len(divisor)):
            result[i + j] = gf_add(result[i + j], gf_mul(divisor[j], coeff))
    return result[-(len(divisor) - 1):]
