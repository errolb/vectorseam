# VectorSeam (`v`, `s`, `n`)

**Where geometry meets perception.**  
*The boundary between state and appearance.*

VectorSeam is an energy-coupled, zero-write state resolution protocol. Instead of allocating memory and compute for an entire spatial volume, VectorSeam tracks unrendered trajectory vectors (`v`) and observer attention gates (`s`). A **Seam** (`Sigma`) crystallizes into active **VectorSpace** (`V`) only when `v` collides with `s` above an energy-scaled threshold (`tau(lambda)`), governed by a spatial budget capacity (`n`). Everything else is pruned at the register gate with zero-write amnesia.

Read [VISION.md](VISION.md) for the architectural thesis and [rfcs/RFC-0001.md](rfcs/RFC-0001.md) for the formal protocol specification.

## Core Architecture

* **`v` (Vector State):** Latent spatial trajectory or environmental field potential. Consumes zero persistent memory until observed.
* **`s` (Seem State):** Active observer gaze, focal query, or hardware sensor gate.
* **`n` (Space Capacity / Budget):** The maximum cardinality `|V| <= n` of active crystallized Seams permitted in VectorSpace at time `t`, scaled dynamically by the energy-cost slider `lambda in [0.0, 1.0]`.
* **`Phi` (Observer Fidelity):** Rendered resolution scaling smoothly from a minimal dark-room glyph (`Phi_min`) up to a full 3D field (`1.0`), protected by Schmitt-trigger hysteresis (`tau_on`, `tau_off`) and slew-rate limiting (`Delta_Phi_max`).
* **Thermal & Energy Telemetry (`TelemetryLog`):** Tracks per-tick register writes, pruned operations, dense baseline cost vs. actual active `Phi`-weighted energy draw (mJ), and cumulative thermal dissipation savings across `lambda` profiles.
* **Adaptive Thermal Governor (`ThermalGovernor`):** Closed-loop thermal feedback controller that accumulates heat from active energy dissipation (`dT/dt = eta * P_actual - cooling * (T - T_ambient)`) and automatically pushes effective `lambda` upward (`lambda_eff = max(lambda_base, lambda_thermal)`) to throttle register writes and fidelity before hitting thermal ceiling `T_crit`.

## Quickstart

Run the full test suite (including `n`-capacity eviction, hysteresis deadband latching, slew-rate smoothing, `lambda = 1.0` survival ceiling, telemetry accounting, adaptive thermal feedback throttling, and CLI benchmark flags):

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

* `VISION.md` — Architectural thesis and handoff manifesto for the `(v, s, n)` protocol.
* `rfcs/RFC-0001.md` — Formal specification covering `(v, s, n)`, `lambda` coupling, `Phi` fidelity, hysteresis rules, energy telemetry accounting, and adaptive thermal feedback.
* `src/vectorseam/core.py` — Core `VectorSpace` registry, `SeamResolver`, `n`-budget capacity solver, and `lambda`-coupled state transitions with closed-loop thermal governance.
* `src/vectorseam/telemetry.py` — Multi-tick energy/thermal telemetry logger (`TickTelemetry`, `TelemetryLog`) and closed-loop `ThermalGovernor` (`ThermalGovernorConfig`).
* `src/vectorseam/bench.py` — CLI benchmark runner (`vectorseam-bench`) supporting custom thermal (`--t-knee`, `--t-crit`, `--cooling-rate`) and energy (`--e-write`, `--e-render`) parameters, outputting Markdown or CSV comparison tables.
* `tests/test_vectorseam.py` — Normative test suite enforcing RFC-0001 invariants, telemetry accounting, adaptive thermal throttling, and CLI parameter flags.
* `.github/workflows/test.yml` — Continuous integration workflow running the unit test suite across Python 3.10–3.13 on push and pull requests.
* `.gitignore` — Standard Python, build artifact, virtual environment, and secret exclusions.
* `LICENSE` — MIT License.
