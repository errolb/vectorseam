# RFC-0003: Virtual Z-Phase Folding & Bloch-Sphere State Compression

- **Status:** Draft
- **Protocol:** vertpoint
- **Scope:** Compact 3D state encoding for crystallized vertices.

---

## 1. Motivation

Dense 3D voxel grids scale as $O(N^3)$ in memory and bandwidth, violating the sub-milliwatt envelope of wearable constellations. **vertpoint** encodes crystallized spatiotemporal vertices using confined Bloch-sphere phase coordinates.

---

## 2. Confined Bloch-Sphere Mapping

- Each crystallized vertex $i$ within a local focal shell is mapped onto a unit sphere state $|\psi_i\rangle$ parameterized by polar angle $\vartheta_i \in [0, \pi]$ and azimuthal phase $\varphi_i \in [0, 2\pi)$:
  $$|\psi_i\rangle = \cos\left(\frac{\vartheta_i}{2}\right)|0\rangle + e^{i\varphi_i}\sin\left(\frac{\vartheta_i}{2}\right)|1\rangle$$
- Radial depth deltas $\Delta Z$ inside the shell are folded into the azimuthal phase $\varphi_i$ (Virtual Z-Phase Folding), allowing continuous depth tracking within a fixed-width register.

---

## 3. Cluster Decoherence

- When multiple vertices share proximity and velocity vectors $v_i$, their phase states couple into a single macro-vertex descriptor.
- When attention shifts away and $s_i$ decays below $\tau_{\text{off}}(\lambda)$, the state decoheres and the register slot is freed without archival writes.
