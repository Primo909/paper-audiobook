[Listen with chapter navigation](https://primo909.github.io/paper-audiobook/episodes/transolver-a-fast-transformer-solver-for-pdes-on-general-geometries-8ab2ae61/)

# Transolver: A Fast Transformer Solver for PDEs on General Geometries

**Authors:** Haixu Wu, Huakun Luo, Haowen Wang, Jianmin Wang, Mingsheng Long
**Date:** 2024-02-04T06:37:38Z
**Version:** 2402.02366v1
**DOI:** Not supplied
**Original paper:** https://arxiv.org/abs/2402.02366v1

## Citation

Haixu Wu, Huakun Luo, Haowen Wang, Jianmin Wang, Mingsheng Long. Transolver: A Fast Transformer Solver for PDEs on General Geometries. 2024-02-04T06:37:38Z. Version: 2402.02366v1. Source: https://arxiv.org/abs/2402.02366v1.

## Audio adaptation

Audio adaptation prepared from the original paper text; mathematical notation is rendered as speech.
Engine: kokoro. Voice: af_heart. Speed: 0.95.

## Duration

Total duration: 01:56:32.050
Duration without appendix: 01:12:55.100
Appendix duration: 00:43:36.950

## Original abstract (verbatim)

```text
Transformers have empowered many milestones across various fields and have recently been applied to solve partial differential equations (PDEs). However, since PDEs are typically discretized into large-scale meshes with complex geometries, it is challenging for Transformers to capture intricate physical correlations directly from massive individual points. Going beyond superficial and unwieldy meshes, we present Transolver based on a more foundational idea, which is learning intrinsic physical states hidden behind discretized geometries. Specifically, we propose a new Physics-Attention to adaptively split the discretized domain into a series of learnable slices of flexible shapes, where mesh points under similar physical states will be ascribed to the same slice. By calculating attention to physics-aware tokens encoded from slices, Transovler can effectively capture intricate physical correlations under complex geometrics, which also empowers the solver with endogenetic geometry-general modeling capacity and can be efficiently computed in linear complexity. Transolver achieves consistent state-of-the-art with 22\% relative gain across six standard benchmarks and also excels in large-scale industrial simulations, including car and airfoil designs.
```

## Chapters

- 00:00:00.000  Paper information
- 00:00:11.150  Opening
- 00:00:31.000  Abstract
- 00:01:53.625  Introduction
- 00:08:09.925  Neural PDE Solvers
- 00:13:36.125  Geometric Deep Learning
- 00:14:35.300  Method
- 00:16:09.525  Learning Physics-Aware Tokens
- 00:22:24.825  Transolver
- 00:29:37.250  Experiments
- 00:38:27.700  Main Results
- 00:51:52.000  Model Analysis
- 00:55:28.425  Conclusions
- 01:12:55.100  Appendix: Implementation Details
- 01:14:59.150  Appendix: Benchmarks
- 01:22:05.150  Appendix: Metrics
- 01:25:32.650  Appendix: Implementations
- 01:33:11.000  Appendix: Full Ablations
- 01:36:35.700  Appendix: Addition Visualizations
- 01:36:48.625  Appendix: Learned Slices
- 01:39:58.950  Appendix: Showcases
- 01:40:36.075  Appendix: Addition Experiments
- 01:40:45.025  Appendix: Model Scalability
- 01:42:20.650  Appendix: Adaptive Multiscale Modeling
- 01:46:05.350  Appendix: Standard Deviations
- 01:50:00.950  Appendix: Full Efficiency Analysis

## Local rights status

Local output only. Public publication is withheld; podcast hosting is a later step.
Publication rights require review:
- Paper rights require consistent verified CC BY 4.0 evidence for this exact version and attribution
- Unreviewed, unknown, conflicting or restrictive license evidence requires manual resolution
- Unresolved model rights/provenance or model identity for Kokoro
- Unresolved voice rights/provenance or model identity for af\_heart
- Extraction warnings require review tied to the exact paper content digest
