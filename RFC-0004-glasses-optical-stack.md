# RFC-0004: Zero-Pixel Stacked RGB E-Ink Optical Observer Front-End

## 1. Overview & Architectural Role
Conventional spatial-computing smart glasses capture dense 2D camera frames and run power-hungry computer vision pipelines before knowing what the user is looking at—violating VectorSeam's zero-write principle and raising privacy concerns.

This specification defines a **zero-pixel, analog optical observer front-end** for VectorSeam `(v, s, n)`. By embedding stacked, bistable RGB electrophoretic (E-Ink) planes directly inside the eyewear lenses, incoming light is chromatically encoded by angle of arrival before reaching a single non-imaging RGB photodiode per lens. The resulting `(R, G, B)` ratios resolve 3D observer gaze (`s`), stereo focal depth (`z_focus`), and a depth-gated zero-write shell without recording a single image pixel or drawing standby power.

## 2. Mapping to VectorSeam `(v, s, n)`
* **Observer Vector (`s`):** Decoded 3D unit gaze ray `(s_x, s_y, s_z)` and stereo focal point `(x, y, z_focus)` derived directly from left and right photodiode `(R, G, B)` ratios.
* **Bistable Zero-Write State (`lambda`-Coupled):** Electrophoretic micro-cells retain their spatial phase masks with `0 mW` static hold power, reconfiguring masks only when the closed-loop thermal/energy governor (`lambda_eff`) permits state updates.
* **Depth-Shell Zero-Write Gate (`z_focus ± delta_z`):** Prunes foreground occluders and background clutter along the line of sight at the optical register gate (`0` voxel writes, `0` heap allocations) before invoking `SeamResolver`.

## 3. Physical Architecture

### 3.1 Multi-Layer Stack ($L_1 \dots L_k$)
The sensor front-end consists of $k \ge 2$ stacked, transmissive or reflective-cavity RGB E-Ink planes separated by fixed optical spacers of thickness $\Delta z$:

* **Subpixel Pitch ($p$):** Transverse spacing of R, G, and B electrophoretic cells ($80\text{--}170\ \mu\text{m}$ standard).
* **Inter-Layer Spacing ($\Delta z$):** Determines angular selectivity:

$$
\theta_{\text{res}} \approx \arctan\left(\frac{p}{k \cdot \Delta z}\right)
$$

* **Optical Path Modes:**
  * **Transmissive Stack:** Light traverses $L_1 \rightarrow L_k$ directly into the photoreceptor. High angular precision; significant per-layer attenuation.
  * **Reflective Zig-Zag Cavity:** Light bounces between two facing RGB E-Ink planes before exiting to the sensor. Preserves photon throughput while multiplying spectral and angular selectivity per bounce.

### 3.2 Chromatic Angle Mapping
Because RGB subpixels are offset across depth layers ($z_1 \dots z_k$), an incoming white ray at angle $(\theta_x, \theta_y)$ intersects a distinct sequence of color cells compared to an on-axis ray $(0, 0)$:

$$
I_{\text{sensor}}(\lambda_{\text{opt}}) = I_{\text{source}}(\lambda_{\text{opt}}) \cdot \prod_{i=1}^{k} T_i\big(x + z_i \tan\theta_x,\ y + z_i \tan\theta_y,\ \lambda_{\text{opt}}\big)
$$

Where $T_i$ is the programmable transmission/reflection state of layer $i$ at optical wavelength $\lambda_{\text{opt}}$. The resulting $(R, G, B)$ ratio at the photoreceptor uniquely encodes the ray's 3D angle of arrival and depth parallax without spatial pixel readout.

### 3.3 Dual-Lens Stereo Parallax & Focal Depth ($z_{\text{focus}}$)
Across left and right lenses separated by interpupillary distance $B_{\text{IPD}}$, decoded horizontal gaze angles $(\theta_{x,L}, \theta_{x,R})$ triangulate exact 3D focal depth $z_{\text{focus}}$ while rejecting unphysical divergent or epipolar-mismatched rays:

$$
z_{\text{focus}} = \frac{B_{\text{IPD}}}{\tan\theta_{x,L} - \tan\theta_{x,R}}, \qquad |\theta_{y,L} - \theta_{y,R}| \le \epsilon_{\text{epipolar}}
$$

### 3.4 Focal Depth-Shell Zero-Write Gate ($z_{\text{focus}} \pm \delta_z$)
To prevent background walls or foreground occluders along the same line-of-sight cone from triggering false voxel allocations, latent trajectories $v_j$ are gated by the stereo vergence shell before reaching `SeamResolver`:

$$
z_j \in [z_{\text{focus}} - \delta_z,\ z_{\text{focus}} + \delta_z]
$$

Any trajectory outside this focal shell is pruned at the optical gate with $0$ voxel writes and $0$ heap allocations.

## 4. Red-Team Guardrails & Fail-Closed Invariants
1. **Calibration Residual Gate:** If a measured photodiode `(R, G, B)` triplet deviates from the calibrated angular lookup table beyond `max_residual` (e.g., flat ambient glare or optical spoofing), `confirmed` evaluates to `False` and `SeamResolver` is never invoked.
2. **Epipolar & Vergence Sanity Check:** Parallel, divergent ($\theta_{x,L} \le \theta_{x,R}$), or vertically mismatched ($|\theta_{y,L} - \theta_{y,R}| > \epsilon_{\text{epipolar}}$) rays fail closed with `0` allocated voxels.
3. **Zero-Pixel Privacy Guarantee:** Because only a single spatially integrated `(R, G, B)` triplet is read per lens, no facial imagery, room geometry, or bystander visuals exist anywhere in hardware buffers or software memory.
