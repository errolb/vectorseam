# VectorSeam (`v`, `s`, `n`)

**Where geometry meets perception.**  
*The boundary between state and appearance.*

VectorSeam is an energy-coupled, zero-write spatial state resolution protocol with closed-loop thermal governance. Instead of allocating memory and compute for an entire spatial volume, VectorSeam tracks unrendered trajectory vectors (`v`) and observer attention gates (`s`). A **Seam** (`Sigma`) crystallizes into active **VectorSpace** (`V`) only when `v` collides with `s` above an energy-scaled threshold (`tau(lambda)`), governed by a spatial budget capacity (`n`). Crystallized Seams are the only geometry that may occupy a sparse voxel octree: cell count is `8^{d(Phi)}`, and trajectories outside the gate allocate zero voxels. Everything else is pruned at the register gate with zero-write amnesia.

Read [VISION.md](VISION.md) for the architectural thesis and [rfcs/RFC-0001.md](rfcs/RFC-0001.md) for the formal protocol specification.

## Core Architecture

* **`v` (Vector State):** Latent spatial trajectory or environmental field potential. Consumes zero persistent memory until observed.
* **`s` (Seem State):** Active observer gaze, focal query, or hardware sensor gate.
* **`n` (Space Capacity / Budget):** The maximum cardinality `|V| <= n` of active crystallized Seams permitted in VectorSpace at time `t`, scaled dynamically by the energy-cost slider `lambda in [0.0, 1.0]`.
* **`Phi` (Observer Fidelity):** Rendered resolution scaling smoothly from a minimal dark-room glyph (`Phi_min`) up to a full 3D field (`1.0`), protected by Schmitt-trigger hysteresis (`tau_on`, `tau_off`) and slew-rate limiting (`Delta_Phi_max`).
* **Sparse Voxel Octree:** Concrete spatial rendering backend. Gate failures allocate 0 voxels. Active Seams allocate `8^{d(Phi)}` quantized cells, with octree depth `d(Phi) = min(d_max, max(1, ceil(Phi * d_max)))`. Depth throttles when `ThermalGovernor` raises `lambda_eff`.
* **Thermal, Energy & Voxel Telemetry (`TelemetryLog`):** Tracks per-tick register writes, pruned operations, dense baseline cost vs. actual active `Phi`-weighted energy draw (mJ), cumulative thermal dissipation savings, and sparse voxel count / bytes against the dense full-depth grid (`N_obs * 8^{d_max}`).
* **Adaptive Thermal Governor (`ThermalGovernor`):** Closed-loop thermal feedback controller that accumulates heat from active energy dissipation (`dT/dt = eta * P_actual - cooling * (T - T_ambient)`) and automatically pushes effective `lambda` upward (`lambda_eff = max(lambda_base, lambda_thermal)`) to throttle register writes, fidelity, and voxel LOD before hitting thermal ceiling `T_crit`.

## Quickstart

Run the full test suite (including `n`-capacity eviction, hysteresis deadband latching, slew-rate smoothing, `lambda = 1.0` survival ceiling, telemetry accounting, adaptive thermal feedback throttling, zero-voxel allocation outside observer gates, `Phi`-coupled voxel LOD, thermal throttling of voxel resolution, and CLI benchmark flags):

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

Run the CLI benchmark sweep across `lambda` profiles with custom thermal and hardware energy parameters:

```bash
PYTHONPATH=src python3 -m vectorseam.bench \
  --ticks 60 --trajectories 32 \
  --thermal-feedback --t-knee 28.0 --t-crit 42.0 --cooling-rate 0.05 \
  --e-write 0.45 --e-render 1.80 \
  --format markdown
```

Or install in editable mode (`pip install -e .`) and invoke `vectorseam-bench` directly.

## Repository Structure

* `VISION.md` — Architectural thesis for the energy-coupled, zero-write `(v, s, n)` protocol and its sparse voxel rendering backend.
* `rfcs/RFC-0001.md` — Formal specification covering `(v, s, n)`, `lambda` coupling, `Phi` fidelity, hysteresis rules, energy telemetry accounting, adaptive thermal feedback, and sparse voxel crystallization.
* `src/vectorseam/core.py` — Core `VectorSpace` registry, `SeamResolver`, `n`-budget capacity solver, `Phi`-coupled sparse voxel crystallization, and `lambda`-coupled state transitions with closed-loop thermal governance.
* `src/vectorseam/telemetry.py` — Multi-tick energy/thermal/voxel telemetry logger (`TickTelemetry`, `TelemetryLog`) and closed-loop `ThermalGovernor` (`ThermalGovernorConfig`). Sparse voxel counts are tracked against the dense full-depth grid.
* `src/vectorseam/bench.py` — CLI benchmark runner (`vectorseam-bench`) supporting custom thermal (`--t-knee`, `--t-crit`, `--cooling-rate`), energy (`--e-write`, `--e-render`), and voxel (`--voxel-depth`, `--voxel-bytes`) parameters. Markdown and CSV tables include mean octree LOD, sparse vs. dense voxel counts, and voxel bytes saved.
* `tests/test_vectorseam.py` — Normative test suite enforcing RFC-0001 invariants, telemetry accounting, adaptive thermal throttling, zero-voxel allocation, `Phi`-coupled voxel LOD, thermal voxel throttling, and CLI parameter flags.
* `.github/workflows/test.yml` — Continuous integration workflow running the unit test suite across Python 3.10–3.13 on push and pull requests.
* `.gitignore` — Standard Python, build artifact, virtual environment, and secret exclusions.
* `LICENSE` — MIT License.
## Open Handoff & Hardware Tracks (MIT License)

My focus is strictly on systems architecture and protocol design—I do not plan to manufacture hardware or lead ongoing maintenance. All specifications, RFCs (including `RFC-0004` for the zero-pixel stacked RGB E-Ink optical observer), and Python reference models in this repository are released under the **MIT License** as an open architectural handoff.

Optical engineers, embedded builders, quantum researchers, and students are actively encouraged to fork this repository, run benchtop experiments, critique the physics, or build commercial and open-source hardware directly from these specs.
