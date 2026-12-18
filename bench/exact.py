"""Exact permutation p values. The registered plan names the tests (sign-flip, group permutation);
the first implementation drew 10,000 random permutations, which is too coarse for Holm correction."""
import itertools

import numpy as np


def signflip_p(d) -> float:
    nz = np.array([x for x in d if x != 0], dtype=float)
    if len(nz) == 0:
        return 1.0
    sums = np.zeros(1)
    for v in nz:                                   # all 2^k signed sums
        sums = np.concatenate([sums + v, sums - v])
    return float(np.mean(np.abs(sums) >= abs(nz.sum()) - 1e-9))


def exact_paired(base):
    def paired(a, b):
        res = base(a, b)
        if res.get("p") is not None:
            tasks = sorted(set(a) & set(b))
            res["p_mc"] = res["p"]
            res["p"] = signflip_p([a[t] - b[t] for t in tasks])
        return res
    return paired


def exact_unpaired(base):
    def unpaired(a, b):
        res = base(a, b)
        if res.get("diff") is not None:
            pool = np.array(a + b, dtype=float)
            idx = np.array(list(itertools.combinations(range(len(pool)), len(a))))
            sa = pool[idx].sum(axis=1)
            diffs = sa / len(a) - (pool.sum() - sa) / len(b)
            res["p_mc"] = res["p"]
            res["p"] = float(np.mean(np.abs(diffs) >= abs(res["diff"]) - 1e-9))
        return res
    return unpaired
