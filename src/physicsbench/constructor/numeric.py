"""Shared authoring format for computational and experimental tasks."""

FORMAT = """
Write the physical answer, source locators and method in solution/answer.md. Freeze the requested observables in
solution/reference/results.json as an object whose keys match the rubric criterion IDs, with finite numbers, nonempty
arrays or strings as values. The solver submits a results.json with those keys. The supplied grade.py checks shapes,
exact labels and elementwise abs(error) <= atol + rtol*abs(reference). Each rubric criterion must include numeric
atol and rtol (zero for exact labels); justify physically meaningful tolerances and specify units, order and acceptance
rules in problem/submission_spec.md. Do not edit grade.py. The reference program is invoked with two positional
arguments: the public problem directory and an output results.json path. It runs offline with Python and NumPy.
"""
