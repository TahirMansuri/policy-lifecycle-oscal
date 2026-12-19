# Artefact: Machine-Checked Policy Lifecycle Governance over OSCAL

Reproduces every number and figure in the paper.

Archived version: https://doi.org/10.5281/zenodo.25395518 · Repository: https://github.com/TahirMansuri/policy-lifecycle-oscal

## Contents
- `tla/PolicyLifecycle.tla`: TLA+ specification (MUTANT = 0 is the correct design; 1-5 are the seeded faults)
- `tla/run_tlc.py`: runs TLC on all configurations and the mutation matrix, writing `results_tlc.json`
- `code/policyflow.py`: lifecycle engine (the same transition relation, with run-time guards P1-P4)
- `code/conformance.py`: compares the engine's state graph with TLC's, writing `results_conformance.json`
- `code/exp_gaps.py`: E2 coverage-gap simulation (90 organisations), writing `results_gaps.json`
- `code/exp_scale.py`: E3 query scalability, writing `results_scale.json`
- `code/analysis.py`: figures and `results_summary.json`
- `data/`: NIST SP 800-53 Rev. 5 OSCAL catalog (v5.2.0) and SP 800-53B baseline profiles, unmodified, from https://github.com/usnistgov/oscal-content

## Requirements
Java 11+, `tla2tools.jar` (https://github.com/tlaplus/tlaplus/releases) placed in `tools/`,
Python 3.10+, `pip install numpy matplotlib compliance-trestle`.

## Run
```
cd tla && python3 run_tlc.py                                   # about 2 min
cd ../code && python3 conformance.py ../results_tlc.json ../results_conformance.json
python3 exp_gaps.py ../data ../results_gaps.json               # about 1 min
python3 exp_scale.py ../data ../results_scale.json /tmp/work   # about 10 min, needs about 1.5 GB of disk
python3 analysis.py .. ../paper/figs
```
All random choices are seeded. The TLC counts are deterministic. Timings depend on the machine.
