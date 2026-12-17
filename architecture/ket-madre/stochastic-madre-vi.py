"""KET II | Stochastic Madre VI. Python 3, NumPy and SciPy.

Run directly for the six saved Chapter V spectra, or pass the path to the
original stochastic-madre-v-results.json to audit its digest and values.
The output is written beside this script only after all checks pass.
"""
from pathlib import Path
import hashlib
import json
import sys

import numpy as np
from scipy.integrate import quad
from scipy.linalg import helmert
from scipy.optimize import brentq

V_SHA = '7ea79c2f468537115500276194556a22d7c29358bb563e82e3824b38bd3de4c8'
V = {0.7:[0.08920803766016226,0.5311552957510475,0.5530103590185955,0.5743694058467091],
     0.8:[0.3957438040437517,0.6847743548310544,0.70210524047657,0.7182723907601909],
     1.0:[0.7178930348827199,0.9185622650367742,0.9316926205773156,0.9436235637388237],
     1.5:[1.328279793935786,1.4500501418196265,1.458473457262161,1.465986725517218],
     2.0:[1.8745646993654488,1.9634375577907865,1.969682871144703,1.9752228440075494],
     3.0:[2.9178351705568852,2.976017775283348,2.980149204373336,2.983800497087186]}
SEED, N = 20, 50000
LAGS = [0.25, 0.5, 1., 2., 4.]
LOG2 = np.log(2.)
counts = {}

def check(label, ok):
    if not ok:
        raise AssertionError(label)
    counts[label] = counts.get(label, 0) + 1

def modes(lam, t):
    if t <= 0:
        raise ValueError("Use a positive lag. The zero-lag limit is infinite.")
    x = 2 * lam * t
    # Use expm1 near zero and log1p in the tail.
    return -0.5 * np.where(x < .5, np.log(-np.expm1(-x)),
                            np.log1p(-np.exp(-x))) / LOG2

def reconstruct(k):
    d = np.array([163,13,-37,-62,-77])/300
    def residual(q):
        return q - k*np.mean(np.sqrt(1-(d/q)**2))
    # A point between the roots for this six-coupling grid.
    q = brentq(residual, .5624, k, xtol=1e-15)
    p = np.arcsin(d/q)
    w = k*np.cos(p[:,None]-p)/5
    h = np.diag(w.sum(axis=1))-w
    basis = helmert(5)
    return np.linalg.eigvalsh(basis @ h @ basis.T)

def logdet(c):
    return 2*np.log(np.diag(np.linalg.cholesky(c))).sum()

def mutual(c):
    return (logdet(c[:4,:4])+logdet(c[4:,4:])-logdet(c))/(2*LOG2)

def run():
    counts.clear()
    audit = len(sys.argv) > 1
    if audit:
        data = Path(sys.argv[1]).read_bytes()
        if hashlib.sha256(data).hexdigest() != V_SHA:
            raise ValueError("Chapter V digest mismatch")
        old = json.loads(data)
        if {r['K']:r['eigenvalues'] for r in old['rows']} != V:
            raise ValueError("Chapter V spectrum mismatch")
    rng = np.random.default_rng(SEED)
    rows = []
    for k, vals in V.items():
        lam = np.array(vals)
        diff = float(np.max(np.abs(reconstruct(k)-lam)))
        check('spectrum', diff < 1e-10 and np.all(lam>0))
        g = lam[0]
        memory = np.mean(1/lam)
        total = lambda t: modes(lam,t).sum()
        one = brentq(lambda t: total(t)-1, 1e-5, 10/g, xtol=1e-14)
        check('one_bit_root', abs(total(one)-1) < 1e-11)
        area = np.pi**2 * memory / (6*LOG2)
        numerical, err = quad(total, 0, np.inf, epsabs=1e-11, epsrel=1e-11)
        check('integral', abs(numerical-area) < 1e-9)
        samples = []
        last = np.inf
        for theta in LAGS:
            t = theta/g
            a = np.exp(-lam*t)
            bits = modes(lam,t)
            exact = bits.sum()
            check('strict_decay', 0 < exact < last)
            last = exact
            joint = np.block([[np.eye(4),np.diag(a)],[np.diag(a),np.eye(4)]])
            check('joint_logdet', abs(mutual(joint)-exact) < 1e-12)
            # New independent stationary pairs for each lag, unit marginal variance.
            x, noise = rng.standard_normal((2,N,4))
            y = x*a + noise*np.sqrt(-np.expm1(-2*lam*t))
            empirical = mutual(np.cov(np.hstack((x,y)),rowvar=False))
            check('sample_covariance', abs(empirical-exact) < .05)
            samples.append(dict(theta=theta,t=t,bits=exact,by_mode=bits.tolist(),
                                empirical_bits=empirical,absolute_error=abs(empirical-exact)))
        rows.append(dict(K=k,rates=vals,spectrum_max_error=diff,integrated_memory=memory,
                         one_bit_time=one,one_bit_theta=g*one,bits_at_t1=total(1.),
                         area_bit_time=area,quadrature=numerical,quad_error_estimate=err,
                         samples=samples))
    return dict(chapter='Stochastic Madre VI',previous_sha256=V_SHA,matched_file=audit,
                model='Stationary linear Gaussian OU, four internal modes, b=1, D>0',
                seed=SEED,pairs_per_lag=N,pairs=N*len(V)*len(LAGS),
                normalized_lags=LAGS,empirical_tolerance_bits=.05,
                estimator='Gaussian plug-in from joint sample covariance, no bias correction',
                checks=counts,passed=sum(counts.values()),rows=rows)

if __name__ == '__main__':
    result = run()
    path = Path(__file__).with_name('stochastic-madre-vi-results.json')
    path.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    print(result['checks'])
    for row in result['rows']:
        print(row['K'],row['one_bit_time'],row['one_bit_theta'],row['bits_at_t1'],
              row['area_bit_time'],row['samples'][2]['bits'],max(s['absolute_error'] for s in row['samples']))
