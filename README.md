# TDDS-R: Thanjavur Dancing Doll–Inspired Search

Research implementation and reproducibility artifacts for **Thanjavur Dancing Doll–Inspired Search with Adaptive Damping and Coupled Oscillations**.

TDDS-R is a derivative-free, box-constrained optimization framework. It combines state-responsive damping, adaptive implicit integration, productivity-gated graph coupling, archive-guided restoring attraction, differential excitation, and selective budget-controlled recovery.

## Reported experimental evidence

| Main benchmark protocol | Value |
|---|---:|
| Official CEC benchmark suites | 2014, 2017, 2019, 2020, 2022 |
| Benchmark problems | 91 |
| Implementations compared | 10 (including TDDS-R) |
| Matched seeds | 30 (1001–1030) |
| Objective calls per main run | 5,000 |
| Initial population | 40 |
| Main-study records | 27,300 |
| Newly executed main records | 19,110 |
| Historical archived main records | 8,190 |
| Main objective evaluations | 136,500,000 |
| Original TDDS mean rank | 9.681 |
| TDDS-R mean rank | 5.648 |
| Best comparator: L-SHADE-ref | 1.912 |
| TDDS-R vs original TDDS median-error W/T/L | 86/0/5 |
| Holm-adjusted p-value vs original TDDS | 4.870e−15 |

See [report/summary.json](report/summary.json), [overall rankings](report/table_09.csv), [paired statistics](report/table_10.csv) and the [results map](docs/RESULTS_MAP.md) for supporting values and the completed study scope. Lower average ranks are better. The comparison includes historical TDDS, PSO and DE records and seven newly executed implementations; these are not all newly rerun on the same machine. The stronger L-SHADE-ref and CMA-ES-ref achieved better rankings, and significant superiority over PSO and DE was not demonstrated after Holm correction.

The main experiment excludes CEC2017 F2 and uses prescribed dimensions/bounds for CEC2019; it is a shortened research protocol, not official competition conditions. Additional factorial ablation, sensitivity, scalability and timing experiments are included. The full controller does not demonstrate significant damping–coupling synergy. Frozen-system energy dissipation does not establish global optimizer convergence.

![Comparison of overall mean ranks](report/figures/figure_21.png)

## Quick start (no benchmark downloads)

Recommended runtime: Linux or Ubuntu on Windows Subsystem for Linux (WSL), Python 3.12, and a compiler for the native benchmark stage. Only Python and the listed packages are required for the synthetic example and archived analysis.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m examples.sphere_demo
python -m unittest discover -s tests -v
python verify_release.py
```

The demo is a small synthetic objective and is not a CEC paper result. The smoke tests verify deterministic objective traces, exact evaluation budgets, feasible solutions and frozen-system numerical energy behavior. They are not an independent replication of the full benchmark study. The original source uses batches of decision vectors with shape (batch size, dimension); a user-provided objective must return one finite scalar loss per row. Use strictly ordered bounds, population at least four, and budget at least the population size.

## Repository layout

```text
TDDS-R/
├── src/
│   ├── revision.py                # revised TDDS-R, new reference comparators
│   ├── optimizers.py              # historical TDDS, PSO and DE
│   └── benchmarks.py              # official CEC native build and adapters
├── examples/                      # synthetic Sphere demonstration
├── tests/                         # lightweight deterministic checks
├── results/                       # raw run evidence and frozen configuration
│   ├── main/                      # 19,110 new main-run records
│   ├── original/                  # 8,190 historical runs and traces
│   ├── ablation/                  # controlled component experiments
│   ├── sensitivity/
│   ├── scalability/
│   ├── timing/
│   └── diagnostics/
├── report/                        # 18 CSV tables, 17 PNG and SVG figures
├── docs/                          # results map, packaging notes, historical README
├── run_revision.py                # calibration and experiment driver
├── run_original.py                # historical implementation rerun driver
├── download_benchmarks.py         # checksum-locked downloads
├── make_revision_report.py        # regenerate statistical tables, figures and manuscript outputs
├── validate.py                    # CEC evaluator validation
├── validate_revision.py           # CEC batch/scalar and algorithm checks
├── audit_release.py               # validate recorded runs (rewrites derived CSVs)
├── verify_release.py              # read-only file integrity check
├── CITATION.cff
├── requirements.txt
└── LICENSE
```

## Regenerate results without rerunning optimization

The report generator reads saved run files in `results/`, including the historical archive. For safe use, make a separate copy of the repository before regeneration (the script writes derived files). The manuscript exports are generated one directory above the repository root by the original report script.

```bash
python verify_release.py
python audit_release.py
python make_revision_report.py
```

The archive is retained as the reference for the reported values. If source or settings differ, do not mix earlier runs with new records. The artifact checksum manifest covers the shipped files; regenerate it intentionally if creating a new release, not after merely running experiments.

## Reproduce the experiments

Use a fresh copy in a separate directory; the supplied `run_revision.py` resumes existing completed keys. For full reruns, move the supplied `results/main/runs.jsonl`, `results/ablation/runs.jsonl`, `results/ablation/original.jsonl`, `results/sensitivity/runs.jsonl`, `results/scalability/runs.jsonl` and `results/timing/runs.jsonl` out of the reproduction copy before launching the corresponding phases. Keep `results/original/` and its historical data when reproducing the reported comparison.

Install the Python dependencies above and make sure `g++` is available. Native CEC evaluators have global caches and relative input paths: use process workers, never concurrent threads.

```bash
# From the repository root.
python download_benchmarks.py --destination benchmarks
# Or use your independently acquired compatible archive:
# python unpack_official.py /path/to/CEC_original_benchmark_downloads.zip benchmarks
python src/benchmarks.py benchmarks
export OPENBLAS_NUM_THREADS=1
export OMP_NUM_THREADS=1
python validate.py benchmarks --output results/validation.json
python run_revision.py --phase calibration
python validate_revision.py
python run_revision.py --phase main --runs 30 --workers 7
python run_revision.py --phase ablation --runs 10 --workers 2
python original_ablation.py
python run_revision.py --phase sensitivity --runs 10 --workers 2
python run_revision.py --phase scalability --runs 30 --workers 4
# Run separately, without simultaneous experiments, for comparable timing:
python run_revision.py --phase timing --runs 5 --workers 1
python frozen_dynamics_check.py
python audit_release.py
python make_revision_report.py
```

The separate synthetic calibration chooses the lowest mean rank across four shifted/rotated functions and five seeds per candidate (five candidates, 2,500 calls each). It freezes the configuration before CEC evaluation. See [results/frozen_config.json](results/frozen_config.json). Sensitivity analysis is diagnostic and does not retrospectively retune the scored comparison.

To independently rerun the original three methods:

```bash
python run_original.py --benchmarks benchmarks --output independently_recomputed_original --runs 30 --budget 5000 --workers 7
```

The report intentionally reads the historical archive until authors explicitly replace the original inputs. Never overwrite archived data without retaining its provenance. Full reruns may take substantial time. Hardware and timing conditions are recorded in [results/environment.json](results/environment.json) and [report/table_16.csv](report/table_16.csv).

## Baseline and statistical interpretation

- PSA and DOA are equation-based local implementations. HOPSO-ref, GRACE-PSO-ref, CMA-ES-ref and L-SHADE-ref are documented local reference variants, not verified author implementations.
- Raw nonnegative errors are used for per-function rank calculations; the numerical floor is used for log ratios only. Known optima are used for evaluation/reporting, not optimization.
- Friedman ranks use per-function mean errors. Wilcoxon tests compare paired problem-level log median-error ratios with Holm correction for nine overall comparisons. The separate suite-level family contains 45 comparisons. The rank-biserial effect, problem-bootstrap intervals and per-function uncertainty are retained.
- Recovery timing includes objective evaluation time and must not be added to it as if they were independent. Peak RSS includes interpreter and library memory.
- All source, tabular and graphical results are distributed as a research artifact, not an acceptance or superiority claim.

## Citations, licenses and third-party assets

The authors listed in [CITATION.cff](CITATION.cff) follow the accompanying manuscript. Please cite the tagged software release and the finalized publication after bibliographic details are available; no DOI has been invented. See [MODEL_REVISION.md](MODEL_REVISION.md) for the model changes.

The supplied original MIT license is retained with its explicit scope. See [LICENSE_SCOPE.md](LICENSE_SCOPE.md) and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Official CEC archives are acquired separately using their source URLs and checksums; no official benchmark files are redistributed here.

For the exact package inventory, see [FILE_MANIFEST.json](FILE_MANIFEST.json). For packaging and validation history, see [docs/RELEASE_NOTES.md](docs/RELEASE_NOTES.md). The manuscript drafts and private reviewer checklist are intentionally not committed.
