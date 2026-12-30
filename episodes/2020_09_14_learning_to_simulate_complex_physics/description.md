[Listen with chapter navigation](https://primo909.github.io/paper-audiobook/episodes/2020_09_14_learning_to_simulate_complex_physics/)

# Learning to Simulate Complex Physics with Graph Networks

**Authors:** Alvaro Sanchez-Gonzalez, Jonathan Godwin, Tobias Pfaff, Rex Ying, Jure Leskovec, Peter W. Battaglia
**Date:** 2020-09-14T16:52:10Z
**Version:** 2002.09405v2
**DOI:** Not supplied
**Original paper:** https://arxiv.org/abs/2002.09405v2

## Citation

Alvaro Sanchez-Gonzalez, Jonathan Godwin, Tobias Pfaff, Rex Ying, Jure Leskovec, Peter W. Battaglia. Learning to Simulate Complex Physics with Graph Networks. 2020-09-14T16:52:10Z. Version: 2002.09405v2. Source: https://arxiv.org/abs/2002.09405v2.

## Audio adaptation

Audio adaptation prepared from the original paper text; mathematical notation is rendered as speech.
Engine: kokoro. Voice: af_heart. Speed: 0.95.

## Duration

Total duration: 01:51:26.925
Duration without appendix: 01:00:35.500
Appendix duration: 00:50:51.425

## Original abstract (verbatim)

```text
Here we present a machine learning framework and model implementation that can learn to simulate a wide variety of challenging physical domains, involving fluids, rigid solids, and deformable materials interacting with one another. Our framework---which we term "Graph Network-based Simulators" (GNS)---represents the state of a physical system with particles, expressed as nodes in a graph, and computes dynamics via learned message-passing. Our results show that our model can generalize from single-timestep predictions with thousands of particles during training, to different initial conditions, thousands of timesteps, and at least an order of magnitude more particles at test time. Our model was robust to hyperparameter choices across various evaluation metrics: the main determinants of long-term performance were the number of message-passing steps, and mitigating the accumulation of error by corrupting the training data with noise. Our GNS framework advances the state-of-the-art in learned physical simulation, and holds promise for solving a wide range of complex forward and inverse problems.
```

## Chapters

- 00:00:00.000  Paper information
- 00:00:12.250  Opening
- 00:00:47.850  Abstract
- 00:01:58.525  Opening
- 00:02:55.825  Introduction
- 00:05:07.625  Related Work
- 00:09:04.400  General Learnable Simulation
- 00:11:46.900  Simulation as Message-Passing on a Graph
- 00:16:31.200  Experimental Methods
- 00:16:42.200  Physical Domains
- 00:18:45.825  GNS Implementation Details
- 00:24:42.500  Training
- 00:28:22.975  Evaluation
- 00:31:36.525  Results
- 00:33:12.725  Simulating Complex Materials
- 00:35:54.525  Multiple Interacting Materials
- 00:38:05.750  Generalization
- 00:40:35.325  Key Architectural Choices
- 00:43:56.925  Comparisons to Previous Models
- 00:46:48.875  Conclusion
- 00:48:19.900  Acknowledgements
- 01:00:35.500  Appendix: Supplementary GNS Model Details
- 01:06:34.775  Appendix: Physical Domains
- 01:10:04.475  Appendix: Implementation Details
- 01:12:59.475  Appendix: Training
- 01:18:45.325  Appendix: Distributional Evaluation Metrics
- 01:20:04.050  Appendix: Architectural Choices with Minor Impact on Performance
- 01:23:09.250  Appendix: Noise-Related Training Parameters
- 01:27:40.750  Appendix: Distributional Evaluation Metrics
- 01:28:37.300  Appendix: Quantitative Results on all Datasets
- 01:32:32.100  Appendix: Inference Times
- 01:39:28.400  Appendix: Example Failure Cases
- 01:40:47.775  Appendix: Continuous Convolution (CConv)
- 01:50:05.425  Appendix: DPI

## Local rights status

Local output only. Public publication is withheld; podcast hosting is a later step.
Publication rights require review:
- Paper rights require consistent verified CC BY 4.0 evidence for this exact version and attribution
- Unreviewed, unknown, conflicting or restrictive license evidence requires manual resolution
- Unresolved model rights/provenance or model identity for Kokoro
- Unresolved voice rights/provenance or model identity for af\_heart
- Extraction warnings require review tied to the exact paper content digest
