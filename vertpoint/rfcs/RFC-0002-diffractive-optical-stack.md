# RFC-0002: Diffractive Surface-Pixel Wavefront Bending & Chromatic Mapping

- **Status:** Draft
- **Protocol:** vertpoint
- **Scope:** Optical front-end physics, stacked RGB E-Ink pixel phase modulation, and stereo parallax triangulation.

---

## 1. Overview

The **VectorSeam** front-end replaces passive protective glass and high-power CMOS image sensors with an active, low-power diffractive optical stack. Surface pixels on stacked chromatic E-Ink layers act as a programmable spatial light modulator (SLM) that bends incoming light waves prior to electronic capture.

---

## 2. Stacked RGB E-Ink Diffractive Layers

1. **Physical Stack:** Three independently addressable chromatic micro-capsule/electrophoretic E-Ink layers (Red, Green, Blue) laminated onto the optical substrate.
2. **Wavefront Bending:** By switching pixel states across the stacked layers, the surface forms localized refractive index gradients and diffraction gratings. Incoming wavefronts from the target focal shell are steered toward peripheral low-power photodiode arrays, while off-axis and out-of-shell wavefronts are diffracted away from the sensing aperture.
3. **Bistable Hold Power:** Because E-Ink pixels retain their physical state without continuous refresh current, static focal-shell steering consumes near-zero hold power, drawing energy only during focal depth transitions.

---

## 3. Chromatic Angle Mapping

- Diffraction angle $\theta_d$ varies directly with optical wavelength $\Lambda \in \{\Lambda_R, \Lambda_G, \Lambda_B\}$ according to grating pitch $d$:
  $$d (\sin \theta_i + \sin \theta_d) = m \Lambda$$
- Measuring relative RGB intensity ratios across low-resolution perimeter photodiodes yields incident ray angles $(\theta_x, \theta_y)$ without a megapixel focal-plane array.

---

## 4. Dual-Lens Stereo Parallax Triangulation

- Left and right optical surfaces separated by interpupillary baseline $B$ decode independent angular vectors $(\theta_{x,L}, \theta_{y,L})$ and $(\theta_{x,R}, \theta_{y,R})$.
- Depth $Z$ is resolved directly via stereo disparity:
  $$Z = \frac{B}{\tan \theta_{x,L} - \tan \theta_{x,R}}$$
- Any ray pair whose computed $Z$ falls outside the active focal shell $[d_{\min}, d_{\max}]$ is discarded at the analog comparator stage before digital bus serialization.
