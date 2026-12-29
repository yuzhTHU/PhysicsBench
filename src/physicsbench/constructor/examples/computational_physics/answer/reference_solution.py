"""Independent largest-exponent check on representative author's grid points."""
import csv
import json
import subprocess
import sys
import tempfile
from pathlib import Path

def main(source, target):
    settings = json.loads((source / 'experiment.json').read_text())
    initial = '\n'.join(f'{x} {y}' for x,y in settings['representative_z0_real_imag'])
    target.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as temp:
        binary = Path(temp) / 'evolve'
        code = Path(__file__).parent / 'reference' / 'trajectory.cpp'
        subprocess.run(['c++', '-std=c++17', '-O3', str(code), '-o', str(binary)], check=True)
        with (target / 'evidence.csv').open('w', newline='') as f:
            w = csv.writer(f)
            w.writerow(['observable','condition','value','unit'])
            for spread, dt in [(1.44,.01),(4.40,.01),(7.84,.01),(7.84,.005)]:
                proc = subprocess.run([str(binary), '.248', str(spread), str(dt)], input=initial,
                                      capture_output=True, text=True, check=True)
                w.writerow(['largest_exponent', f'Ci=.248,spread={spread},dt={dt}',
                            float(proc.stdout), 'inverse model time'])
if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
