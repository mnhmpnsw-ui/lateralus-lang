"""Regression + hardening tests for issue #1466.

`Dual` implemented the reflected-operand protocol only partially: it had
`__radd__` / `__rsub__` / `__rmul__` but NOT `__rtruediv__` (and not
`__rpow__`). Any expression with a numeric numerator and a Dual denominator —
the ordinary reciprocal `1/x` — raised TypeError instead of differentiating.

Section 1 reproduces the reporter's case (1 failing on the unpatched source,
1 control that must keep passing).

Section 2 hardens beyond the report: the full reflected-operand protocol
(`scalar ** Dual` had the same gap), sign/fraction/identity cases, the
ZeroDivisionError contract, error contracts for non-positive bases, and
consistency between the reflected path and the equivalent explicit form.

Run from the repository root:  python3 tests/test_math_engine_1466.py
"""
import math

from lateralus_lang.math_engine import Dual, derivative, dual_sin

RESULTS = []


def check(name, fn, expect):
    """expect(value, exc) -> bool; exactly one of the two is not None."""
    try:
        got, exc = fn(), None
    except Exception as e:  # noqa: BLE001 - the error contract is under test
        got, exc = None, e
    ok = expect(got, exc)
    RESULTS.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {name}"
          + (f"  got={got!r}" if ok and got is not None else "")
          + (f"  raised={type(exc).__name__}" if ok and exc is not None else "")
          + ("" if ok else f"  value={got!r} exc={exc!r}"))


def expect_raises(expected="ValueError"):
    return lambda v, e: e is not None and expected in f"{type(e).__name__}: {e}"


near = lambda target, tol=1e-9: (lambda v, e: e is None and abs(v - target) < tol)

satisfies = lambda pred: (lambda v, e: e is None and pred(v))

# --------------------------------------------------------------------------
# Section 1 - the reporter's regression set (issue #1466)
# --------------------------------------------------------------------------
check("S1 control x/2 at 2.0",
      lambda: derivative(lambda x: x / 2, 2.0),
      near(0.5))

check("S1 reciprocal 1/x at 2.0",
      lambda: derivative(lambda x: 1 / x, 2.0),
      near(-0.25))

# --------------------------------------------------------------------------
# Section 2 - hardening beyond the report
# --------------------------------------------------------------------------
# The reflected-operand protocol, complete: scalar ** Dual was the same gap.
check("S2 scalar/Dual direct 1/Dual(2,1)",
      lambda: 1 / Dual(2.0, 1.0),
      satisfies(lambda d: d.val == 0.5 and abs(d.dot + 0.25) < 1e-12))

check("S2 reflected pow 2**x at 2.0",
      lambda: derivative(lambda x: 2 ** x, 2.0),
      near(4.0 * math.log(2.0)))

check("S2 reflected pow direct 2**Dual(0,1)",
      lambda: 2 ** Dual(0.0, 1.0),
      satisfies(lambda d: d.val == 1.0 and abs(d.dot - math.log(2.0)) < 1e-12))

check("S2 reflected pow fractional base (1/2)**x at 1.0",
      lambda: derivative(lambda x: 0.5 ** x, 1.0),
      near(0.5 * math.log(0.5)))

# Signs, fractions, other magnitudes through the public API.
check("S2 reciprocal at -3.0",
      lambda: derivative(lambda x: 1 / x, -3.0),
      near(-1.0 / 9.0))

check("S2 reciprocal at 0.5",
      lambda: derivative(lambda x: 1 / x, 0.5),
      near(-4.0))

check("S2 scalar numerator 3/x at 2.0",
      lambda: derivative(lambda x: 3 / x, 2.0),
      near(-0.75))

check("S2 float numerator 2.5/x at 5.0",
      lambda: derivative(lambda x: 2.5 / x, 5.0),
      near(-0.1))

# Identity through double reciprocation: 1/(1/x) == x.
check("S2 double reciprocal is identity at 3.0",
      lambda: derivative(lambda x: 1 / (1 / x), 3.0),
      near(1.0))

# Composition with the already-working reflected ops.
check("S2 mixed expression (1+2*x)/x at 4.0",
      lambda: derivative(lambda x: (1 + 2 * x) / x, 4.0),
      near(-1.0 / 16.0))

check("S2 reciprocal of dual_sin at pi/2 via reflected div",
      lambda: derivative(lambda x: 1 / dual_sin(x), math.pi / 2),
      near(0.0, tol=1e-9))

# Error contracts.
check("S2 1/Dual(0,1) raises ZeroDivisionError",
      lambda: 1 / Dual(0.0, 1.0),
      expect_raises("ZeroDivisionError"))

check("S2 0**Dual raises ValueError (log undefined)",
      lambda: 0 ** Dual(2.0, 1.0),
      expect_raises("ValueError"))

check("S2 (-2)**Dual raises ValueError (log undefined)",
      lambda: (-2) ** Dual(2.0, 1.0),
      expect_raises("ValueError"))

# Consistency: reflected path equals the equivalent explicit quotient.
check("S2 reflected equals explicit quotient",
      lambda: (1 / Dual(7.0, 1.0)).dot - (Dual(1.0) / Dual(7.0, 1.0)).dot,
      near(0.0, tol=1e-15))

# Dual/Dual and Dual/scalar keep working (existing behavior controls).
check("S2 Dual/Dual at 2.0",
      lambda: derivative(lambda x: x / x, 2.0),
      near(0.0))

check("S2 Dual/scalar at 6.0",
      lambda: derivative(lambda x: x / 3, 6.0),
      near(1.0 / 3.0))

# --------------------------------------------------------------------------
fails = RESULTS.count(False)
print(f"\n{len(RESULTS) - fails} passes, {fails} failures")
raise SystemExit(0 if fails == 0 else 1)
