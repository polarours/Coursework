"""Sweep the finite-difference step size and report the relative error.

The textbook advice is "use h = 1e-4" or "use 1e-5", usually without showing
why. The why is a U-shaped curve: too large a step and the truncation error of
the difference formula dominates, too small and floating-point cancellation
does. This script measures the curve for the network in solution/nn.py.

Analytic gradients are recovered without touching the implementation:
backward() applies W -= lr * dW, so calling it with lr = 1.0 leaves
W_after = W_before - dW, and dW = W_before - W_after.

Run: python3 tests/gradient_check.py
"""

import copy
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "solution"))
from nn import TwoLayerNet  # noqa: E402


def flatten_params(net):
    """Yield (name, getter, setter) for every scalar parameter."""
    for d in range(len(net.W1)):
        for h in range(len(net.W1[d])):
            yield (
                f"W1[{d}][{h}]",
                lambda d=d, h=h: net.W1[d][h],
                lambda v, d=d, h=h: net.W1[d].__setitem__(h, v),
            )
    for h in range(len(net.b1)):
        yield (
            f"b1[{h}]",
            lambda h=h: net.b1[h],
            lambda v, h=h: net.b1.__setitem__(h, v),
        )
    for h in range(len(net.W2)):
        for c in range(len(net.W2[h])):
            yield (
                f"W2[{h}][{c}]",
                lambda h=h, c=c: net.W2[h][c],
                lambda v, h=h, c=c: net.W2[h].__setitem__(c, v),
            )
    for c in range(len(net.b2)):
        yield (
            f"b2[{c}]",
            lambda c=c: net.b2[c],
            lambda v, c=c: net.b2.__setitem__(c, v),
        )


def total_loss(net, X, y):
    probs, _ = net.forward(X)
    return net.loss(probs, y)


def analytic_gradients(net, X, y):
    """Recover dW by exploiting backward()'s W -= lr * dW update."""
    before = copy.deepcopy(net)
    probs, cache = net.forward(X)
    net.backward(probs, y, cache, 1.0)  # lr = 1.0  =>  W_after = W_before - dW

    after = {n: g() for n, g, _ in flatten_params(net)}
    return {n: g() - after[n] for n, g, _ in flatten_params(before)}


def relu_signs(net, X):
    """Which side of the kink each hidden unit sits on, for every sample."""
    _, (_, Z1, _, _) = net.forward(X)
    return tuple(z > 0 for row in Z1 for z in row)


def numeric_gradient(net, X, y, get, setv, h):
    """Central difference, plus whether the perturbation crossed a ReLU kink.

    ReLU is not differentiable at zero. If f(x+h) or f(x-h) lands on the other
    side of the kink for any unit, the difference quotient is not the derivative
    of anything, and no choice of h fixes it. Detecting the crossing is exact:
    compare the sign pattern of every pre-activation before and after.
    """
    base_signs = relu_signs(net, X)
    old = get()
    setv(old + h)
    plus = total_loss(net, X, y)
    crossed = relu_signs(net, X) != base_signs
    setv(old - h)
    minus = total_loss(net, X, y)
    crossed = crossed or relu_signs(net, X) != base_signs
    setv(old)
    return (plus - minus) / (2 * h), crossed


def main():
    net = TwoLayerNet(D=4, H=5, C=3, seed=7)
    X = [
        [0.10, -0.20, 0.30, 0.40],
        [-0.50, 0.60, 0.70, -0.80],
        [0.90, 0.11, -0.12, 0.13],
        [-0.14, 0.15, -0.16, 0.17],
        [0.18, 0.19, 0.20, -0.21],
        [-0.22, -0.23, 0.24, 0.25],
    ]
    y = [0, 1, 2, 0, 1, 2]

    analytic = analytic_gradients(copy.deepcopy(net), X, y)

    print(f"{'h':>8}  {'max rel err':>12}  {'mean rel err':>12}  excluded")
    print("-" * 62)
    rows = []
    for exponent in range(2, 10):
        h = 10.0 ** (-exponent)
        errs = []
        clean_worst = 0.0
        crossed_count = 0
        for name, get, setv in flatten_params(net):
            a = analytic[name]
            n, crossed = numeric_gradient(net, X, y, get, setv, h)
            if crossed:
                crossed_count += 1
            # The floor is 1e-8, not machine epsilon. softmax is invariant to a
            # constant shift, so the bias gradient db2 is mathematically zero;
            # dividing two ~1e-17 residues produces a relative error near 1.0
            # that says nothing about correctness. CS231n uses the same floor.
            denom = max(1e-8, abs(a) + abs(n))
            rel = abs(a - n) / denom
            if crossed:
                continue  # not the derivative of anything; excluded from the max
            errs.append(rel)
            clean_worst = max(clean_worst, rel)
        mean = sum(errs) / len(errs) if errs else float("nan")
        rows.append((h, clean_worst, mean, crossed_count))
        print(f"{h:>8.0e}  {clean_worst:>12.3e}  {mean:>12.3e}  {crossed_count} crossed")

    best = min(rows, key=lambda r: r[1])
    print("-" * 62)
    print(f"best h = {best[0]:.0e} with max relative error {best[1]:.3e}")
    tiny = sum(1 for v in analytic.values() if abs(v) < 1e-8)
    print(f"{len(analytic)} parameters checked, {tiny} of them have |grad| < 1e-8")
    print("(those are dominated by the 1e-8 floor; their relative error is not informative)")

    # A gradient check that always passes is worthless: perturb one gradient and
    # confirm the same procedure catches it.
    print()
    print("sanity check — deliberately break one analytic gradient:")
    name, get, setv = next(iter(flatten_params(net)))
    analytic[name] *= 1.5
    h = best[0]
    a, (n, _crossed) = analytic[name], numeric_gradient(net, X, y, get, setv, h)
    rel = abs(a - n) / max(1e-8, abs(a) + abs(n))
    print(f"  {name}: analytic*1.5 vs numeric -> relative error {rel:.3e}")
    print(f"  would be caught: {rel > 1e-4}")


if __name__ == "__main__":
    main()
