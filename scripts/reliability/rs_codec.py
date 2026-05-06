"""
Reed-Solomon Encoder/Decoder over GF(2^8) for HBM ECC simulation.

Convention: codeword stored as [parity(nsym) | data(k)]
  Polynomial: c(x) = c[0] + c[1]*x + ... + c[n-1]*x^(n-1)
  Parity in low-degree positions, data in high-degree positions.
  Generator roots: alpha^0, alpha^1, ..., alpha^(nsym-1)
"""

from galois_field import (
    gf_mul, gf_add, gf_pow, gf_div, gf_inv,
    _exp_table, _log_table, ALPHA
)


class RSCodec:
    """Reed-Solomon codec for RS(N, K) over GF(2^8)."""

    def __init__(self, n, k):
        self.n = n
        self.k = k
        self.nsym = n - k
        self.t = self.nsym // 2

        # Generator polynomial g(x) = prod_{i=0}^{nsym-1} (x - alpha^i)
        # Stored as ascending coefficients: g[0] + g[1]*x + ... + g[nsym]*x^nsym
        self.gen = [1]
        for i in range(self.nsym):
            ai = gf_pow(ALPHA, i)
            new_gen = [0] * (len(self.gen) + 1)
            for j in range(len(self.gen)):
                new_gen[j] = gf_add(new_gen[j], gf_mul(self.gen[j], ai))
                new_gen[j + 1] = gf_add(new_gen[j + 1], self.gen[j])
            self.gen = new_gen

    def encode(self, data):
        """
        Systematic encoding.
        Input: data = [d0, d1, ..., d_{k-1}]
        Output: codeword = [p0, ..., p_{nsym-1}, d0, d1, ..., d_{k-1}]
        """
        assert len(data) == self.k

        # Build message polynomial m(x) = d0*x^nsym + d1*x^(nsym+1) + ... + d_{k-1}*x^(n-1)
        msg = [0] * self.nsym + list(data)

        # Divide msg(x) by g(x), get remainder
        # Long division from highest degree down
        work = list(msg)
        for i in range(self.k):
            pos = self.n - 1 - i  # Start from highest degree
            coeff = work[pos]
            if coeff != 0:
                for j in range(self.nsym + 1):
                    work[pos - self.nsym + j] = gf_add(
                        work[pos - self.nsym + j],
                        gf_mul(self.gen[j], coeff)
                    )

        # Remainder is in work[0..nsym-1]
        parity = work[:self.nsym]
        return parity + list(data)

    def _eval_poly(self, coeffs, x):
        """Evaluate polynomial (ascending coeff order) at x."""
        result = 0
        xi = 1
        for c in coeffs:
            result = gf_add(result, gf_mul(c, xi))
            xi = gf_mul(xi, x)
        return result

    def syndromes(self, codeword):
        """Compute syndromes S_i = c(alpha^i) for i = 0..nsym-1."""
        return [self._eval_poly(codeword, gf_pow(ALPHA, i)) for i in range(self.nsym)]

    def has_error(self, codeword):
        """Check if any syndrome is non-zero."""
        return any(s != 0 for s in self.syndromes(codeword))

    def decode(self, received):
        """
        Decode received codeword.
        Returns: (data, num_errors, success)
          data: corrected k data symbols or None
          num_errors: detected error count
          success: True if correction succeeded
        """
        syns = self.syndromes(received)

        if all(s == 0 for s in syns):
            return list(received[self.nsym:]), 0, True

        # Berlekamp-Massey to find error locator
        sigma = self._berlekamp_massey(syns)
        num_errors = len(sigma) - 1

        if num_errors > self.t:
            return None, num_errors, False

        # Chien search for error positions
        err_pos = []
        for i in range(self.n):
            # Evaluate sigma at alpha^(-i)
            val = self._eval_poly(sigma, gf_pow(ALPHA, (255 - i) % 255 if i > 0 else 0))
            if i == 0:
                val = self._eval_poly(sigma, 1)
            else:
                val = self._eval_poly(sigma, gf_pow(ALPHA, 255 - i))
            if val == 0:
                err_pos.append(i)

        if len(err_pos) != num_errors:
            return None, num_errors, False

        # Compute error values
        err_vals = self._compute_error_values(syns, err_pos)
        if err_vals is None:
            return None, num_errors, False

        # Apply correction
        corrected = list(received)
        for pos, val in zip(err_pos, err_vals):
            corrected[pos] = gf_add(corrected[pos], val)

        # Verify: syndromes must be zero after correction
        if self.has_error(corrected):
            return None, num_errors, False

        # Re-encode verification: ensure corrected data produces the same codeword
        # This catches miscorrections where syndromes happen to vanish
        corrected_data = corrected[self.nsym:]
        re_encoded = self.encode(corrected_data)
        if re_encoded != corrected:
            return None, num_errors, False

        return corrected_data, num_errors, True

    def _berlekamp_massey(self, syns):
        """Berlekamp-Massey algorithm for error locator polynomial."""
        n = len(syns)
        s = list(syns)

        # sigma(x) coefficients, ascending
        C = [0] * (n + 1)
        C[0] = 1
        B = [0] * (n + 1)
        B[0] = 1
        L = 0
        m = 1
        b = 1

        for r in range(n):
            # Discrepancy
            d = s[r]
            for i in range(1, L + 1):
                d = gf_add(d, gf_mul(C[i], s[r - i]))

            if d == 0:
                m += 1
            elif 2 * L <= r:
                T = list(C)
                coeff = gf_div(d, b)
                for i in range(m, n + 1):
                    C[i] = gf_add(C[i], gf_mul(coeff, B[i - m]))
                L = r + 1 - L
                B = T
                b = d
                m = 1
            else:
                coeff = gf_div(d, b)
                for i in range(m, n + 1):
                    C[i] = gf_add(C[i], gf_mul(coeff, B[i - m]))
                m += 1

        return C[:L + 1]

    def _compute_error_values(self, syns, positions):
        """Compute error magnitudes using direct matrix solution."""
        ne = len(positions)
        if ne == 0:
            return []

        # Build system: S_j = sum_l e_l * alpha^(j * pos_l)
        # Matrix A[j][l] = alpha^(j * pos_l)
        A = []
        for j in range(ne):
            row = []
            for l in range(ne):
                row.append(gf_pow(ALPHA, (j * positions[l]) % 255) if j * positions[l] > 0
                          else 1 if j == 0 or positions[l] == 0 else gf_pow(ALPHA, (j * positions[l]) % 255))
            A.append(row)

        b_vec = list(syns[:ne])

        # Gaussian elimination over GF(2^8)
        A = [list(row) for row in A]
        b_vec = list(b_vec)

        for col in range(ne):
            # Find pivot
            pivot = -1
            for row in range(col, ne):
                if A[row][col] != 0:
                    pivot = row
                    break
            if pivot == -1:
                return None

            A[col], A[pivot] = A[pivot], A[col]
            b_vec[col], b_vec[pivot] = b_vec[pivot], b_vec[col]

            inv_diag = gf_inv(A[col][col])
            for row in range(ne):
                if row == col or A[row][col] == 0:
                    continue
                factor = gf_mul(A[row][col], inv_diag)
                for c in range(ne):
                    A[row][c] = gf_add(A[row][c], gf_mul(factor, A[col][c]))
                b_vec[row] = gf_add(b_vec[row], gf_mul(factor, b_vec[col]))

        return [gf_div(b_vec[i], A[i][i]) for i in range(ne)]


def classify_result(original_data, decoded_data, num_errors, success):
    if num_errors == 0:
        return "NO_ERROR"
    if not success or decoded_data is None:
        return "DUE"
    if decoded_data == original_data:
        return "DCE"
    return "SDC"
