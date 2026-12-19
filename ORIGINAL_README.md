> Historical README preserved for provenance. File and command names refer to the original TDDS archive; use the root README for the revised repository.

# TDDS: reproducible reference implementation and measured results

**Thanjavur Dancing Doll-Inspired Search with Adaptive Damping and Coupled Oscillations.**

This release contains an executable reference implementation of the proposed
Section 3 model, actual benchmark outcomes, raw independent-run traces,
controller diagnostics, recovery-event logs, CSV tables and scientific figures.
It is an exploratory, compute-bounded experiment, not an official competition
submission or evidence of universal superiority.

## Executed study

- All 30 CEC2014 functions, 29 CEC2017 functions (F2 excluded), 10 CEC2019
  problems, 10 CEC2020 functions and 12 CEC2022 functions: **91 problems**.
- Main comparison: **30 runs per problem and algorithm**, **5,000 objective
  evaluations/run**, population **40**, seeds **1001-1030**.
- Algorithms: TDDS, explicit constricted PSO, and explicit DE/rand/1/bin.
- Main dimension: 10; CEC2019 F1/F2/F3 retain dimensions 9/16/18 and their
  problem-specific bounds. No arbitrary-dimensional CEC2019 extension.
- Ablation: 8 declared problems, 6 configurations, 10 runs/configuration.
- Sensitivity: 4 declared problems, 7 settings, 10 runs/setting. This exploratory
  analysis does not select or retrospectively tune the reported defaults.
- Initialisation and recovery objective calls count against the exact budget.
- Known optimal values are available only to validation/reporting code and
  are never supplied to the optimisers.

Open `report/index.html` after extracting the full archive. It contains 13
tables and Figures 6-15. CSV and vector SVG files are included separately.
`results/main/raw_runs.csv` is the long-format main result dataset.

## Reproduce (Linux, Python 3.12, g++)

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python download_benchmarks.py --destination benchmarks
python src/benchmarks.py benchmarks
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python validate.py benchmarks --output results/validation.json
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python run_experiments.py --benchmarks benchmarks --output results/main --runs 30 --budget 5000 --workers 3
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python run_experiments.py --benchmarks benchmarks --output results/ablation --runs 10 --budget 5000 --workers 2 --ablation
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python run_experiments.py --benchmarks benchmarks --output results/sensitivity --runs 10 --budget 5000 --workers 2 --sensitivity
python frozen_dynamics_check.py
python make_report.py
```

The runner resumes individual completed files only when settings match.
To rerun from scratch, use a new output folder or remove the corresponding
experiment directory. Do not combine different code versions in one results
directory. The native libraries use global caches and relative file paths:
use processes, not concurrent Python threads, for benchmark evaluations.

## Implementation decisions beyond the manuscript

The manuscript leaves several coefficients unspecified. Every executed value
is explicit in `Config` and `results/*/settings.json`; these are documented
reference defaults, not experimentally established optimal parameters.

1. Controller weights: activity=2, success=1, stagnation=2, diversity=2.
2. Recovery uses an exact ceil(0.3 * D) coordinate mask, minimum one coordinate;
   the two differential archive indices exclude the recovering agent.
3. Existing graph-edge weights receive a machine-positive floor to prevent
   exponential underflow from destroying the ring. No new edges are added.
4. Boundary folding is followed by zero velocity on repaired coordinates.
5. Current positions may worsen. Personal/global archives update only on
   strict improvement. Recovery archive inputs are frozen within each batch.
6. An ablation named NoCoupling removes the Laplacian force; neighbourhood
   archive guidance remains enabled. NoAdaptiveDamping fixes damping at 0.775.
7. Frozen-system energy checks exclude capping, repair, changing coefficients,
   excitation and recovery, exactly as required by the stated identity.

## Native benchmark provenance and portability

Official downloads originate from the benchmark organiser's repositories:

- https://github.com/P-N-Suganthan/CEC2014
- https://github.com/P-N-Suganthan/CEC2017-BoundContrained
- https://github.com/P-N-Suganthan/CEC2019
- https://github.com/P-N-Suganthan/2020-Bound-Constrained-Opt-Benchmark
- https://github.com/P-N-Suganthan/2022-SO-BO

`benchmark_sources_lock.json` records exact archive URLs, sizes and SHA-256.
The downloader rejects changed bytes. `provenance/build_manifest.json` records
source hashes and adapter changes. The native adapters remove unused Windows
headers, remove the CEC2019 MATLAB gateway, add a C ABI entry point, and correct
CEC2014's `%Lf` input format to `%lf` for reading double values on Linux.
Objective formulas, shifts and rotations are otherwise retained.

Validation checks 88 known transformed minimisers, finite evaluations for the
three special CEC2019 functions, exact partial-sweep budgets, feasible finite
evaluations, deterministic reruns, monotone archives and recovery execution.
CEC2017 F9's transformed minimiser is obtained by solving M(x-shift)=1;
the raw shift is not itself that evaluator's Levy minimiser.

The public source/results archive excludes third-party benchmark source and
data; its checksum-verified downloader retrieves them. A separate original-
download archive is supplied for data access. Its contents retain the original
authors' terms and are not relicensed by this project. Before uploading that
separate third-party archive, check the benchmark authors' redistribution terms.

## Interpretation and remaining work

These are actual computations, not simulated or manually assigned results.
Poor TDDS outcomes are retained. Do not describe an overall TDDS win unless
the included tables substantiate it.

The planned manuscript's PSA/HOPSO/DOA comparisons, competition-scale budgets,
additional dimensions, isolated runtime scaling, dedicated memory measurements,
and engineering applications are **not completed**. Table 12 / Figure 15 report
measured concurrent elapsed times and a cost split, not dimension-scaling results.
The main study began with three workers and continued with six; settings record
the worker history. Timing is exploratory and subject to contention.

Statistical comparisons use per-function median errors, paired Wilcoxon tests,
Holm correction across ten TDDS-vs-baseline comparisons, and suite-wise Friedman
tests. Smaller ranks are better. Negative rank-biserial effects favour TDDS.
Absolute errors are not pooled numerically across differently scaled functions.
Success rate uses a stated absolute threshold of 1e-8; this is not a substitute
for each competition's official scoring. Plot-only log floors never alter CSV data.

## Public release checklist

The archive is ready to upload as an executable research supplement. Add the
actual authors, affiliations and repository/DOI identifiers before publication;
none have been invented. Do not upload the supplied sample-paper PDFs as part
of this project. Retain this README and the provenance files with the release.
