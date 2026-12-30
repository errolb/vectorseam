# VISION: vertpoint

## The Core Thesis

Spatial computing has hit a fundamental energy and thermal wall because current architectures treat perception as a continuous, brute-force camera problem. Capturing megapixel frames at 60–120 Hz and running neural networks over empty, un-attended rooms burns watt-hours on noise before a single useful decision is made.

**vertpoint** rests on a simple principle: **intelligence at the edge should be lazy by physical design.**

Instead of filtering irrelevant reality in software after paying the silicon and memory tax, **vertpoint** pushes selection all the way forward into the lens surface itself.

---

## Three Pillars of Physical Laziness

### 1. Wavefront Selection Before Silicon (VectorSeam)
Glass should not be passive, and sensors should not be firehoses. By placing active diffractive pixels on stacked RGB E-Ink layers directly in the optical path, the lens surface acts as a bistable programmable wave-bender. It steers light from attended focal shells onto low-resolution angular photodiodes while physically rejecting background wavefronts—burning zero compute on empty space.

### 2. Hardware Amnesia by Default
Memory writes and bus transfers dominate edge energy budgets. Every incoming ray vector passes through a hardware focal-shell and dwell-time gate. Unless observer attention dwells past $\tau(\lambda)$, the system enforces a **zero-write gate**. Un-dwelled space is forgotten immediately at the register boundary without touching DRAM or flash.

### 3. Elastic Fidelity Across a Wearable Constellation
A pair of glasses should not carry the battery or thermal burden of an entire room. Through a unified energy-cost slider ($\lambda$) and fidelity parameter ($\Phi$), **vertpoint** scales smoothly from ultra-low-power dark-room glyphs up to dense 3D Z-phase folded fields—offloading state seamlessly across rings, watches, and ambient room nodes whenever they enter proximity.

---

## Open Architecture Handoff

**vertpoint** is designed as a clean, modular protocol specification for optics engineers, FPGA/ASIC designers, and low-power AI builders. The core state equations, hysteresis rules, and reference simulation are open under the MIT License so hardware and firmware specialists can fork, test, and claim the remaining implementation RFCs.
