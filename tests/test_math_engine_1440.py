"""Regression + hardening tests for issue #1440.

Newton-Raphson's default numerical derivative used a fixed absolute step
(1e-8). For large |x| the step is below ULP(x), so x ± h collapse back to x,
the central difference is exactly zero, and the solver aborts with a false
"derivative too small" error before making a single update.

Section 1 reproduces the reporter's set: 4 failures on the unpatched source,
7 controls that must keep passing.

Section 2 hardens beyond the report: fine-structure functions at large |x|,
extreme magnitudes, accuracy at scale, the explicit-h contract, and the
error contract for pathological inputs.

Run from the repository root:  python3 tests/test_math_engine_1440.py
"""
import math

from lateralus_lang.math_engine import _numerical_deriv, newton_raphson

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


near = lambda target, tol=1e-6: (lambda v, e: e is None and abs(v - target) < tol)

satisfies = lambda pred: (lambda v, e: e is None and pred(v))

# --------------------------------------------------------------------------
# Section 1 — the reporter's regression set (issue #1440)
# --------------------------------------------------------------------------
# 4 cases that fail on the unpatched source (default df path, large |x|):
check("S1 root +1e9 (default df)",
      lambda: newton_raphson(lambda x: x - 1_000_000_000.0, 1_000_000_010.0),
      near(1e9))
check("S1 root -1e9 (default df)",
      lambda: newton_raphson(lambda x: x + 1_000_000_000.0, -1_000_000_010.0),
      near(-1e9))
check("S1 root +1e10 (default df)",
      lambda: newton_raphson(lambda x: x - 10_000_000_000.0, 10_000_000_010.0),
      near(1e10))
check("S1 root -1e10 (default df)",
      lambda: newton_raphson(lambda x: x + 10_000_000_000.0, -10_000_000_010.0),
      near(-1e10))

# 7 controls that must keep passing:
check("S1 root 2.0 ordinary (default df)",
      lambda: newton_raphson(lambda x: x - 2.0, 5.0), near(2.0))
check("S1 root -3.5 ordinary (default df)",
      lambda: newton_raphson(lambda x: x + 3.5, 10.0), near(-3.5))
check("S1 root +1e9 explicit df",
      lambda: newton_raphson(lambda x: x - 1_000_000_000.0, 1_000_000_010.0,
                             df=lambda x: 1.0),
      near(1e9))
check("S1 quadratic root (default df)",
      lambda: newton_raphson(lambda x: x * x - 4.0, 9.0), near(2.0))
check("S1 quadratic negative root (default df)",
      lambda: newton_raphson(lambda x: x * x - 4.0, -9.0), near(-2.0))
check("S1 sin root near pi (default df)",
      lambda: newton_raphson(math.sin, 3.0),
      satisfies(lambda v: abs(math.sin(v)) < 1e-9))
check("S1 constant nonzero still raises",
      lambda: newton_raphson(lambda x: 5.0, 1.0),
      expect_raises("ValueError"))

# --------------------------------------------------------------------------
# Section 2 — hardening beyond the report
# --------------------------------------------------------------------------
# Fine-structure function at large |x|: variation window ~10 around 1e9.
# A step proportional to |x| would overshoot the window; the ULP-floor
# ladder resolves it.
check("S2 cubic fine-structure at 1e9 converges",
      lambda: newton_raphson(lambda x: (x - 1e9) ** 3 - 1.0, 1e9 + 10.0,
                             tol=1e-6),
      near(1e9 + 1.0, tol=1e-3))

# Extreme magnitude: step selection must not overflow at 1e300.
check("S2 linear at 1e300",
      lambda: newton_raphson(lambda x: x - 1e300, 1.0000000001e300),
      near(1e300, tol=1e284))

# Accuracy at scale: roundoff noise of a single minimal step is suppressed
# by the agreement ladder (single-step error at these points is 6-27%).
check("S2 x^2 derivative at +1e9 accurate",
      lambda: _numerical_deriv(lambda x: x * x, 1e9),
      satisfies(lambda d: abs(d - 2e9) / 2e9 < 1e-4))
check("S2 x^2 derivative at -1e9 accurate",
      lambda: _numerical_deriv(lambda x: x * x, -1e9),
      satisfies(lambda d: abs(d + 2e9) / 2e9 < 1e-4))
check("S2 sin(x/1e8) derivative at 1e9 accurate",
      lambda: _numerical_deriv(lambda t: math.sin(t / 1e8), 1e9),
      satisfies(lambda d: abs(d - math.cos(10.0) / 1e8) / (abs(math.cos(10.0)) / 1e8) < 1e-4))

# Ordinary scales: estimates identical to the historical fixed-step path.
check("S2 sin at 1.0 identical to historical h=1e-8",
      lambda: _numerical_deriv(math.sin, 1.0),
      satisfies(lambda d: d == (math.sin(1.0 + 1e-8) - math.sin(1.0 - 1e-8)) / 2e-8))
check("S2 x=0 keeps the 1e-8 floor",
      lambda: _numerical_deriv(lambda x: x * x, 0.0),
      satisfies(lambda d: d == 0.0))

# Explicit h contract: callers forcing a step get exactly that step.
check("S2 explicit h honored",
      lambda: _numerical_deriv(lambda x: x ** 2, 3.0, h=1e-6),
      satisfies(lambda d: abs(d - 6.0) < 1e-9))

# Error contract at pathological inputs: non-finite x yields a zero
# estimate (solver raises), never a hang or a NaN spray.
check("S2 x=+inf yields zero estimate",
      lambda: _numerical_deriv(lambda t: 1.0, math.inf), satisfies(lambda d: d == 0.0))
check("S2 x=-inf yields zero estimate",
      lambda: _numerical_deriv(lambda t: 1.0, -math.inf), satisfies(lambda d: d == 0.0))
check("S2 constant at 1e9 yields zero estimate",
      lambda: _numerical_deriv(lambda t: 5.0, 1e9), satisfies(lambda d: d == 0.0))

# Exactness: linear functions at reported magnitudes land on the exact
# representable root in one update.
check("S2 linear 1e9 exact root",
      lambda: newton_raphson(lambda x: x - 1_000_000_000.0, 1_000_000_010.0),
      satisfies(lambda v: v == 1e9))

# --------------------------------------------------------------------------
fails = RESULTS.count(False)
print(f"\n{len(RESULTS) - fails} passes, {fails} failures")
raise SystemExit(0 if fails == 0 else 1)
