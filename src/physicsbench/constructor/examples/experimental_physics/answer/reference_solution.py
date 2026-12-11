"""Independent line-width and paired-shot contrast estimates from the public tables."""
import csv
import sys
from collections import defaultdict
from pathlib import Path
import numpy as np
from scipy.optimize import curve_fit
from scipy.optimize import brentq

def groups(path, keys):
    result = defaultdict(list)
    with path.open() as f:
        for row in csv.DictReader(f):
            vals = {k: float(v) for k, v in row.items()}
            result[tuple(vals[k] for k in keys)].append(vals)
    return result

def line_shape(x, amplitude, center, width):
    return amplitude / (1 + 4 * ((x - center) / width) ** 2)

def decay(t, fast, slow, fraction, initial):
    return initial * (fraction * np.exp(-t / fast) + (1 - fraction) * np.exp(-t / slow))

def main(source, target):
    target.mkdir(exist_ok=True, parents=True)
    with (target / 'evidence.csv').open('w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['observable', 'condition', 'value', 'unit'])
        for host in [497, 813]:
            for kind, keys in [('single', ['depth']), ('dual', ['run','s497','s813'])]:
                for key, obs in groups(source / f'{kind}_{host}.csv', keys).items():
                    x = np.array([v['detuning'] for v in obs])
                    y = np.array([v['excitation'] for v in obs])
                    pars, _ = curve_fit(line_shape, x, y, p0=[max(y), 0, 200],
                                        bounds=([0, -300, 1], [1.3, 300, 20000]), maxfev=5000)
                    condition = f'{kind}-{host}-{key}'
                    w.writerow(['effective_FWHM', condition, pars[2], 'Hz'])
                    w.writerow(['carrier_fit', condition, pars[0], 'fraction'])
            curves = defaultdict(list)
            for key, obs in groups(source / f'paired_{host}.csv', ['run','s497','s813','tau']).items():
                # For uniformly sampled common phase the marginal variance is A²/8
                # for peak-to-peak contrast A. At low contrast readout noise biases this upward.
                samples = np.array([[v['p1'],v['p2']] for v in obs])
                samples = samples[np.isfinite(samples).all(axis=1)]
                if len(samples) < 5:
                    continue
                contrast = np.sqrt(8) * np.std(samples, axis=0, ddof=1).mean()
                curves[key[:-1]].append((key[-1], contrast))
                w.writerow(['moment_contrast', f'{host}-{key}', contrast, 'fraction'])
            for key, curve in curves.items():
                t, c = np.array(sorted(curve)).T
                if len(t) < 5 or t[0] > 0.01 or min(c) >= c[0]/np.e:
                    continue
                fit, _ = curve_fit(decay, t, c, p0=[.01,.8,.4,c[0]],
                                   bounds=([.0001,.01,0,0],[2,50,1,1.3]), maxfev=4000)
                crossing = brentq(lambda a: decay(a,*fit)-fit[-1]/np.e, 0, 200)
                if crossing <= t[-1]:
                    w.writerow(['paired_1e', f'{host}-{key}', crossing, 's'])
if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
