# RFC-0001: Core Protocol, State Variables, and Zero-Write Gate

- **Status:** Accepted
- **Protocol:** vertpoint (formerly VectorSeam / foldspace core)
- **Scope:** Canonical terminology, state variables, crystallization rules, and hysteresis thresholds.

---

## 1. Terminology

- **Seam:** The structural boundary between physical optics and digital state, defining active focal depth shells and hardware write-gate constraints.
- **Seem:** The observer-dependent representation of attended space, weighted by gaze dwell, trajectory, and fidelity budget.
- **Vertex:** A crystallized spatiotemporal anchor persisted to state memory after surviving the zero-write gate.

---

## 2. State Variables

Each candidate spatial locus $i$ is tracked transiently by two primary state variables:

- **Vector ($v_i \in \mathbb{R}^3$):** Decoded angular trajectory and stereo parallax depth vector derived from the VectorSeam diffractive front-end.
- **Seem ($s_i \in [0, 1]$):** Accumulated observer attention weight driven by dwell duration within the active focal depth shell.

---

## 3. Collision Crystallization & Zero-Write Pruning

1. **Focal-Shell Entry:** Rays decoded from dual-lens chromatic angle mapping are tested against the active focal depth shell $[d_{\min}, d_{\max}]$. Rays outside the shell are dropped immediately.
2. **Dwell Accumulation:** Inside the focal shell, $s_i$ integrates observer dwell over discrete ticks $\Delta t$, bounded by a slew-rate limiter $\Delta s_{\max}$ to reject transient noise and rapid saccade artifacts.
3. **Schmitt-Trigger Hysteresis:**
   - A transient candidate crystallizes into a persisted **Vertex** only when $s_i \ge \tau_{\text{on}}(\lambda)$.
   - Once crystallized, the vertex remains active until $s_i$ decays below $\tau_{\text{off}}(\lambda)$, where $\tau_{\text{off}}(\lambda) < \tau_{\text{on}}(\lambda)$.
4. **Zero-Write Gate:** If $s_i < \tau_{\text{on}}(\lambda)$ and the locus is not currently crystallized, **no write operation** is issued to main state memory or downstream buses.

---

## 4. Unified Energy-Cost Slider ($\lambda$)

All thresholds, decay rates, and spatial capacities couple to a normalized energy-cost parameter $\lambda \in [0, 1]$ (where $\lambda = 0$ is maximum fidelity and $\lambda = 1$ is minimum power):

- **Birth Threshold:** $\tau_{\text{on}}(\lambda) = \tau_0 + k_\tau \lambda$
- **Decay Rate:** $\gamma(\lambda) = \gamma_0 + k_\gamma \lambda$
- **Spatial Capacity:** $n(\lambda) = \lfloor n_{\max} (1 - \alpha \lambda) \rfloor$
- **Observer Fidelity ($\Phi$):** Scales angular bin resolution and Z-phase quantization depth inversely with $\lambda$.
