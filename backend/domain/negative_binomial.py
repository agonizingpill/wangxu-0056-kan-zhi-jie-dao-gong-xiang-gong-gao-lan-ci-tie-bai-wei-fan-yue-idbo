"""Fit an exposure-offset NB2 count model using regularized maximum likelihood."""
import numpy as np
from scipy.optimize import minimize
from scipy.special import gammaln

from core.errors import DomainError
from domain.flip_history import fingerprint


def covariates(visibility, category, rainy):
    return [1, visibility == "eye", visibility == "edge", category == "activity", category == "emergency", rainy]


def learn(history):
    if len(history) < 30 or len({row["visibility"] for row in history}) < 2:
        raise DomainError(409, "Flip forecast requires 30 count windows covering several slot positions")
    x = np.array([covariates(row["visibility"], row["category"], row["rainy"]) for row in history], dtype=float)
    visits = np.array([row["visits"] for row in history])
    observed = np.array([row["flips"] for row in history])
    if not np.any(observed):
        raise DomainError(409, "Observed flip evidence has no nonzero readings")
    offset = np.log(visits / 100)

    def objective(params):
        log_mu = np.clip(offset + x @ params[:-1], -12, 12)
        shape = np.exp(-params[-1])
        total = np.logaddexp(np.log(shape), log_mu)
        likelihood = (
            gammaln(observed + shape) - gammaln(shape) - gammaln(observed + 1)
            + shape * (np.log(shape) - total) + observed * (log_mu - total)
        )
        return float(-np.sum(likelihood) + .15 * np.dot(params[1:-1], params[1:-1]))

    init = np.zeros(x.shape[1] + 1)
    init[0] = np.log(np.sum(observed) / np.sum(visits / 100.0))
    init[-1] = -2.0
    fitted = minimize(objective, init, method="L-BFGS-B", bounds=[(-8, 8)] * x.shape[1] + [(-6, 2)])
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
