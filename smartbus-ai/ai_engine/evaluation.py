"""Only compute classification rates when the denominator exists."""

from statistics import mean, median


def capacity_metrics(actual, predicted, capacities):
    tp = fp = fn = tn = 0
    for value, estimate, limit in zip(actual, predicted, capacities, strict=True):
        if value > limit:
            if round(float(estimate)) > limit:
                tp += 1
            else:
                fn += 1
        elif round(float(estimate)) > limit:
            fp += 1
        else:
            tn += 1
    return {
        "tp": tp,
        "tn": tn,
        "fp": fp,
        "fn": fn,
        "precision": tp / (tp + fp) if tp + fp else None,
        "recall": tp / (tp + fn) if tp + fn else None,
    }


def drift(errors, reference):
    """Operational review flag, not a statistical significance test."""
    observed = mean(map(abs, errors)) if errors else None
    status = "Insufficient data"
    if len(errors) >= 30 and reference is not None:
        status = "Review" if observed > reference * 1.5 else "Within threshold"
    return dict(
        samples=len(errors),
        status=status,
        observed_mae=observed,
        reference_mae=reference,
    )


def summarize(errors):
    return dict(
        n=len(errors),
        mae=round(mean(map(abs, errors)), 2),
        median=round(median(map(abs, errors)), 2),
        rmse=round(mean(x * x for x in errors) ** 0.5, 2),
    )
