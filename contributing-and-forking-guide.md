# Contributing & Forking Guide

**VectorSeam (`v1.0.0`)** is released as an open-source reference architecture, mathematical specification (`RFC-0001`), and deterministic benchmark CLI (`vectorseam-bench`).

This project is intentionally structured for **handoff and experimentation**. Whether you want to submit a Pull Request here or hard-fork the ruleset into your own cellular automata, voxel engine, or spatial rendering pipeline, you are encouraged to take it and run with it.

---

## Quick Start for Builders

1. **Fork & clone** the repository.
2. **Run the test suite** to verify the baseline state-folding, hysteresis, and thermal feedback invariants:
   ```bash
   pytest
   ```
3. **Run the benchmark CLI** to inspect multi-tick energy and thermal telemetry:
   ```bash
   vectorseam-bench --thermal-feedback --t-knee 65 --t-crit 85
   ```
4. **Read `RFC-0001`** before changing core state transition equations (`v`, `s`, `tau(lambda)`, `gamma(lambda)`, `n(lambda)`), so any modifications stay intentional and documented.

---

## Concrete Fork & Contribution Ideas

If you are looking for a self-contained project to build on top of VectorSeam, start with one of these tracks:

### 1. Real-Time 2D / 3D Visualizer (Highest Impact)
* **Goal:** Render multi-tick cluster crystallization, Schmitt-trigger boundary stabilization, and thermal decoherence visually.
* **Approaches:**
  * Lightweight Python viewer (`pygame`, `matplotlib` animation, or `vispy`) reading telemetry streams from `vectorseam-bench`.
  * Browser-based WebGL / Three.js / WASM frontend with live sliders for `lambda`, `tau_on`/`tau_off`, and observer focal depth (`Phi`).

### 2. High-Throughput Engine Port (Rust / C++ / Compute Shaders)
* **Goal:** Scale the Python reference tick loop from thousands of cells to millions of voxels in real time.
* **Approaches:**
  * Port the deterministic tick loop and zero-write spatial pruning table to **Rust** (with `pyo3` bindings or a standalone binary).
  * Map the cellular grid onto **WGSL / GLSL compute shaders** to test parallel collision-based crystallization at 60+ FPS.

### 3. Cellular Automata & Rule-Space Sweeps
* **Goal:** Explore emergent behavior across different neighborhood topologies and feedback curves.
* **Approaches:**
  * Test Moore vs. Von Neumann vs. continuous radial neighborhoods for `v` (trajectory) collisions.
  * Run parameter sweeps across hysteresis band widths (`tau_on - tau_off`) and cooling rates (`--cooling-rate`) to map phase transitions between frozen crystals, dynamic gliders, and thermal collapse.

### 4. Hardware & Edge-Gating Prototypes
* **Goal:** Test VectorSeam's zero-write pruning and thermal throttling on constrained hardware.
* **Approaches:**
  * Run `vectorseam-bench` on a Raspberry Pi, Jetson, or microcontroller to validate real-world power draw against `--e-write` and `--e-render` cost models.
  * Hook a live depth sensor or eye/gaze tracker into the observer parameter (`Phi`) to drive real-time focal-shell culling.

---

## Pull Request Guidelines (If Contributing Upstream)

If you submit a PR back to this repository rather than maintaining a separate fork:

* **Keep the core deterministic:** Randomness must remain seeded and reproducible across runs.
* **Preserve zero-write invariants:** Any optimization or feature must respect zero-write pruning for sub-threshold states.
* **Include unit tests:** Add or update tests under `tests/` and ensure the GitHub Actions CI workflow passes cleanly.
* **Document rule changes:** If your PR alters the mathematical behavior in `RFC-0001`, include a short note or `RFC-0002` draft explaining the change and its telemetry impact.

---

## License & Attribution

VectorSeam is open-source under the repository's `LICENSE`. You do not need permission to fork, port, or commercialize derivative engines—just keep the license notice intact and have fun building.
