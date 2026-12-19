# Third-party benchmarks and reference implementations

The official CEC benchmark archives are obtained from the organisers independently, using the URLs and SHA-256 checksums in [benchmark_sources_lock.json](benchmark_sources_lock.json). No official archive, benchmark input data, copied native evaluator or compiled shared library is packaged in this public-release candidate.

| Suite | Upstream repository |
|---|---|
| CEC2014 | https://github.com/P-N-Suganthan/CEC2014 |
| CEC2017 | https://github.com/P-N-Suganthan/CEC2017-BoundContrained |
| CEC2019 | https://github.com/P-N-Suganthan/CEC2019 |
| CEC2020 | https://github.com/P-N-Suganthan/2020-Bound-Constrained-Opt-Benchmark |
| CEC2022 | https://github.com/P-N-Suganthan/2022-SO-BO |

The native build script performs limited Linux adapter modifications documented in `results/build_manifest.json`. Users must review the upstream materials' terms for their intended use. These assets retain their original authorship and terms.

The following sources are recorded in the supplied implementation documentation:

- PSA: Ab. Aziz & Ab. Aziz (2022), https://doi.org/10.3390/a15060214.
- HOPSO: Chernyak et al. (2025), https://doi.org/10.1371/journal.pone.0326173; author repository https://github.com/yuryuri/hopso.
- DOA: Al Omari et al. (2024), https://doi.org/10.22266/ijies2024.0630.63.
- GRACE-PSO: Wu et al. (2026), https://doi.org/10.3390/biomimetics11090664.
- CMA-ES: Hansen (2016), https://arxiv.org/abs/1604.00772.
- L-SHADE: Tanabe & Fukunaga (2014), https://doi.org/10.1109/CEC.2014.6900380.

PSA and DOA are local equation-based implementations; HOPSO-ref, GRACE-PSO-ref, CMA-ES-ref and L-SHADE-ref are local variants, not author-certified reproductions. The list is taken from the existing supplement; it is not an independent confirmation of upstream code fidelity or permissions.

Python dependencies have their own licenses. See `requirements.txt` for versions. No dependency source trees are vendored.
