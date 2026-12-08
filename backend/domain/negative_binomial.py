"""Fit an exposure-offset NB2 count model using regularized maximum likelihood."""
import os

# The design matrix here is only six columns wide, so a BLAS thread pool adds
# nothing but dispatch overhead and spin-wait CPU, which can starve a
# CPU-capped container of its 900 ms budget. Pin the backends to one thread
# before numpy/scipy load them.
for _var in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ.setdefault(_var, "1")

import numpy as np  # noqa: E402
from scipy.optimize import minimize  # noqa: E402
from scipy.special import gammaln  # noqa: E402

from core.errors import DomainError  # noqa: E402
from domain.flip_history import fingerprint  # noqa: E402


def covariates(visibility, category, rainy):
    return [1, visibility == "eye", visibility == "edge", category == "activity", category == "emergency", rainy]


def learn(history):
    if len(history) < 30 or len({row["visibility"] for row in history}) < 2:
        raise DomainError(409, "Flip forecast requires 30 count windows covering several slot positions")
    x = np.array([covariates(row["visibility"], row["category"], row["rainy"]) for row in history], dtype=float)
    visits = np.array([row["visits"] for row in history], dtype=float)
    observed = np.array([row["flips"] for row in history], dtype=float)
    if not np.any(observed):
        raise DomainError(409, "Observed flip evidence has no nonzero readings")
    offset = np.log(visits / 100)
    counts = observed.astype(np.int64)
    peak = int(counts.max())
    constant = gammaln(observed + 1)

    def objective(params):
        beta, log_shape_inv = params[:-1], params[-1]
        eta = offset + x @ beta
        log_mu = np.clip(eta, -12, 12)
        mu = np.exp(log_mu)
        shape = np.exp(-log_shape_inv)
        total = np.log(shape + mu)
        # Counts are integers, so gammaln(y+r)-gammaln(r) is the prefix sum of
        # log(r+k) over k<y; one short cumsum replaces a long special-function
        # call, which keeps fitting fast as readings pile up into the tens of
        # thousands.
        gamma_ratio = np.concatenate(([0.0], np.cumsum(np.log(shape + np.arange(peak)))))
        likelihood = (
            gamma_ratio[counts] - constant
            + shape * (np.log(shape) - total) + observed * (log_mu - total)
        )
        nll = float(-np.sum(likelihood) + .15 * np.dot(beta[1:], beta[1:]))
        live = (eta > -12) & (eta < 12)
        resid = np.where(live, shape * (observed - mu) / (shape + mu), 0.0)
        grad_beta = -(resid @ x)
        grad_beta[1:] += .3 * beta[1:]
        # digamma(y+r)-digamma(r) is the prefix sum of 1/(r+k) over k<y.
        digamma_ratio = np.concatenate(([0.0], np.cumsum(1.0 / (shape + np.arange(peak)))))
        dll_dshape = digamma_ratio[counts] + np.log(shape) - total + (mu - observed) / (shape + mu)
        return nll, np.append(grad_beta, shape * float(np.sum(dll_dshape)))

    init = np.zeros(x.shape[1] + 1)
    init[0] = np.log(np.sum(observed) / np.sum(visits / 100.0))
    init[-1] = -2.0
    fitted = minimize(objective, init, jac=True, method="L-BFGS-B", bounds=[(-8, 8)] * x.shape[1] + [(-6, 2)])
    if not fitted.success or not np.isfinite(fitted.fun):
        raise DomainError(409, "Count model could not converge from this board history")
    return fitted.x[:-1], {
        "method": "negative_binomial_nb2", "training_windows": len(history),
        "dispersion": round(float(np.exp(fitted.x[-1])), 6),
        "coefficients": fitted.x[:-1].round(7).tolist(), "training_sha256": fingerprint(history),
    }


def predict(coeff, slot, notice, plan):
    values = covariates(slot["visibility"], notice["category"], plan["rainy"])
    estimate = float(np.exp(np.clip(np.dot(values, coeff), -12, 12)) * plan["estimated_visits"] / 100)
    return round(estimate, 3)
