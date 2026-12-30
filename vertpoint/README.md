# vertpoint

**A diffractive surface-pixel and zero-write register protocol for ultra-low-power spatial AI.**

Conventional spatial AI pipelines capture dense, full-frame RGB video first and rely on power-hungry silicon to discard irrelevant background data afterward. **vertpoint** inverts this pipeline by placing a programmable wave-optics gate directly on the lens surface and enforcing hardware-level amnesia at the register layer.

---

## Optical Front-End: Diffractive Surface-Pixel Modulation (VectorSeam)

Rather than acting as a passive window or a conventional display, the **VectorSeam** front-end uses active surface pixels as a low-power spatial light modulator (SLM) to bend, steer, and filter incoming wavefronts before light ever reaches an image sensor or photodiode array.

### Core Optical Mechanics

1. **Wavefront Bending via Stacked RGB E-Ink Pixels**
   - Active surface pixels across stacked chromatic E-Ink layers create localized refractive and diffractive phase gradients.
   - By modulating pixel states at sub-milliwatt bistable hold power, the surface physically bends incoming light waves—steering rays from attended focal zones onto the sensing path while deflecting or attenuating out-of-focus background wavefronts.

2. **Chromatic Angle Mapping**
   - Because diffraction angles are wavelength-dependent, the stacked RGB layers encode incident ray angles $(\theta_x, \theta_y)$ directly into chromatic shifts.
   - Downstream photodiodes decode angular trajectory from spectral ratios rather than requiring high-resolution megapixel readout.

3. **Dual-Lens Stereo Parallax Triangulation**
   - Paired left/right diffractive surfaces establish baseline stereo parallax across the encoded angular streams.
   - Intersection of decoded ray vectors resolves depth shells in real time without running dense stereo-matching neural networks.

4. **Hardware Focal-Depth Zero-Write Gate**
   - The optical stack couples directly into **vertpoint**'s register layer (`SeamResolver`).
   - Incoming rays falling outside the active focal shell—or failing to dwell past the attention threshold $\tau(\lambda)$—are blocked at the bus level, enforcing zero-write hardware amnesia for un-dwelled space.

### Signal Flow Summary

```text
Incoming Wavefront ──► Stacked RGB E-Ink Surface Pixels (Diffraction / Wave Bending)
                              │
                              ▼
                   Chromatic Angle Encoding (θx, θy)
                              │
                              ▼
              Dual-Lens Stereo Parallax Depth Triangulation
                              │
                              ▼
             Focal-Shell & Dwell Gate [τ(λ)] ──► Zero-Write Drop (Un-dwelled)
                              │
                              ▼ (Dwelled Vertex)
               Z-Phase Folded State Register
```

---

## Architecture Overview

- **Seam vs. Seem:** *Seam* defines the structural boundaries, focal shells, and hardware write gates; *Seem* defines the observer-dependent rendering and attention-weighted state variables (`v` for vector trajectory, `s` for seem/attention).
- **Schmitt-Trigger Hysteresis & Slew-Rate Limiting:** Prevents register thrashing at focal boundaries using dual thresholds ($\tau_{\text{on}}, \tau_{\text{off}}$) and bounded state transitions.
- **Unified Energy-Cost Slider ($\lambda$) & Fidelity ($\Phi$):** Dynamically scales birth thresholds $\tau(\lambda)$, decay rates $\gamma(\lambda)$, and spatial capacity $n(\lambda)$ across thermal and battery envelopes.
- **Virtual Z-Phase Folding:** Compresses local 3D field transitions into confined Bloch-sphere representations rather than dense voxel grids.
- **Elastic Wearable Constellation:** Coordinates proximity-scaled bandwidth across smart glasses, sub-milliwatt rings, watches, and ambient wall nodes.

---

## RFC Roadmap & Status

| RFC | Title | Status |
| :--- | :--- | :--- |
| [RFC-0001](rfcs/RFC-0001-core-protocol.md) | Core Protocol, State Variables, and Zero-Write Gate | **Accepted** |
| [RFC-0002](rfcs/RFC-0002-diffractive-optical-stack.md) | Diffractive Surface-Pixel Wavefront Bending & Chromatic Mapping | **Draft** |
| [RFC-0003](rfcs/RFC-0003-z-phase-folding.md) | Virtual Z-Phase Folding & Bloch-Sphere State Compression | **Draft** |
| [RFC-0004](rfcs/RFC-0004-thermal-energy-envelope.md) | Closed-Loop Thermal Throttling & $\lambda$ Energy Scaling | **Draft** |
| RFC-0005 | Physical E-Ink SLM Driver Timing & Bistable Wavefront Profiles | **Open for Contributors** |
| RFC-0006 | RTL / Verilog Zero-Write Register & Hysteresis Gate Implementation | **Open for Contributors** |
| RFC-0007 | Dual-Lens Stereo Calibration & Rapid Saccade Compensation | **Open for Contributors** |
| RFC-0008 | Elastic Constellation Discovery & Sub-Milliwatt BLE/UWB Sync | **Open for Contributors** |

---

## Quickstart

Run the reference model simulation:

```bash
python3 model.py
```

Update Git and build a clean handoff archive:

```bash
./update_git_zip.sh "Update vertpoint architecture"
```
