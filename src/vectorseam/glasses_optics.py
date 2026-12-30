import math
from dataclasses import dataclass


@dataclass
class OpticalStackConfig:
    layers: int = 3
    pitch_um: float = 120.0
    dz_um: float = 400.0
    bounces: int = 2


@dataclass(frozen=True)
class DecodedOpticalGate:
    theta_x_deg: float
    theta_y_deg: float
    direction: tuple[float, float, float]
    residual: float
    confirmed: bool


@dataclass(frozen=True)
class StereoFocalPoint:
    x_m: float
    y_m: float
    z_focus_m: float
    vergence_deg: float
    epipolar_error_deg: float
    confirmed: bool


def angular_resolution_deg(cfg: OpticalStackConfig) -> float:
    effective_layers = cfg.layers * cfg.bounces
    return math.degrees(math.atan(cfg.pitch_um / (effective_layers * cfg.dz_um)))


def simulate_ray(
    theta_x_deg: float,
    theta_y_deg: float,
    cfg: OpticalStackConfig,
    x0_um: float = 0.0,
    y0_um: float = 0.0,
) -> tuple[float, float, float]:
    tx = math.radians(theta_x_deg)
    ty = math.radians(theta_y_deg)

    cell_spectra = {
        0: (0.88, 0.08, 0.04),
        1: (0.06, 0.88, 0.06),
        2: (0.04, 0.08, 0.88),
    }

    rgb = [1.0, 1.0, 1.0]
    for step in range(cfg.layers * cfg.bounces):
        z_i = step * cfg.dz_um
        x_hit = x0_um + z_i * math.tan(tx)
        y_hit = y0_um + z_i * math.tan(ty)

        ix = math.floor(x_hit / cfg.pitch_um)
        iy = math.floor(y_hit / cfg.pitch_um)
        cell_idx = (ix + 2 * iy + step) % 3

        t_r, t_g, t_b = cell_spectra[cell_idx]
        rgb[0] *= t_r
        rgb[1] *= t_g
        rgb[2] *= t_b

    total = sum(rgb)
    return tuple(round(c / total, 4) for c in rgb)


def angles_to_unit_vector(theta_x_deg: float, theta_y_deg: float) -> tuple[float, float, float]:
    dx = math.tan(math.radians(theta_x_deg))
    dy = math.tan(math.radians(theta_y_deg))
    dz = 1.0
    norm = math.sqrt(dx * dx + dy * dy + dz * dz)
    return (dx / norm, dy / norm, dz / norm)


def world_point_to_stereo_angles(
    x_m: float,
    y_m: float,
    z_m: float,
    ipd_m: float = 0.064,
) -> tuple[tuple[float, float], tuple[float, float]]:
    if z_m <= 0.0:
        raise ValueError("Target depth z_m must be positive in front of the lenses.")
    half_ipd = ipd_m / 2.0
    left_tx = math.degrees(math.atan2(x_m + half_ipd, z_m))
    left_ty = math.degrees(math.atan2(y_m, z_m))
    right_tx = math.degrees(math.atan2(x_m - half_ipd, z_m))
    right_ty = math.degrees(math.atan2(y_m, z_m))
    return (left_tx, left_ty), (right_tx, right_ty)


def build_calibration_lut(
    cfg: OpticalStackConfig,
    candidate_angles: list[tuple[float, float]],
) -> dict[tuple[float, float], tuple[float, float, float]]:
    return {angle: simulate_ray(angle[0], angle[1], cfg) for angle in candidate_angles}


def decode_rgb_to_gate(
    measured_rgb: tuple[float, float, float],
    lut: dict[tuple[float, float], tuple[float, float, float]],
    max_residual: float = 0.02,
) -> DecodedOpticalGate:
    best_angle = (0.0, 0.0)
    best_dist = float("inf")

    for angle, ref_rgb in lut.items():
        dist = math.sqrt(sum((a - b) ** 2 for a, b in zip(measured_rgb, ref_rgb)))
        if dist < best_dist:
            best_dist = dist
            best_angle = angle

    confirmed = best_dist <= max_residual
    direction = angles_to_unit_vector(*best_angle) if confirmed else (0.0, 0.0, 0.0)
    return DecodedOpticalGate(
        theta_x_deg=best_angle[0],
        theta_y_deg=best_angle[1],
        direction=direction,
        residual=round(best_dist, 6),
        confirmed=confirmed,
    )


def triangulate_stereo_focus(
    left_eye_rgb: tuple[float, float, float],
    right_eye_rgb: tuple[float, float, float],
    lut: dict[tuple[float, float], tuple[float, float, float]],
    ipd_m: float = 0.064,
    max_residual: float = 0.02,
    max_epipolar_diff_deg: float = 1.5,
    min_vergence_deg: float = 0.05,
) -> StereoFocalPoint:
    left_gate = decode_rgb_to_gate(left_eye_rgb, lut, max_residual=max_residual)
    right_gate = decode_rgb_to_gate(right_eye_rgb, lut, max_residual=max_residual)

    if not (left_gate.confirmed and right_gate.confirmed):
        return StereoFocalPoint(0.0, 0.0, 0.0, 0.0, 0.0, confirmed=False)

    epipolar_err = abs(left_gate.theta_y_deg - right_gate.theta_y_deg)
    vergence_deg = left_gate.theta_x_deg - right_gate.theta_x_deg

    if epipolar_err > max_epipolar_diff_deg or vergence_deg < min_vergence_deg:
        return StereoFocalPoint(
            x_m=0.0,
            y_m=0.0,
            z_focus_m=0.0,
            vergence_deg=round(vergence_deg, 6),
            epipolar_error_deg=round(epipolar_err, 6),
            confirmed=False,
        )

    tan_l = math.tan(math.radians(left_gate.theta_x_deg))
    tan_r = math.tan(math.radians(right_gate.theta_x_deg))
    disparity = tan_l - tan_r
    if disparity <= 1e-9:
        return StereoFocalPoint(0.0, 0.0, 0.0, round(vergence_deg, 6), round(epipolar_err, 6), confirmed=False)

    z_focus = ipd_m / disparity
    x_focus = 0.5 * z_focus * (tan_l + tan_r)
    mean_ty = 0.5 * (left_gate.theta_y_deg + right_gate.theta_y_deg)
    y_focus = z_focus * math.tan(math.radians(mean_ty))

    return StereoFocalPoint(
        x_m=round(x_focus, 6),
        y_m=round(y_focus, 6),
        z_focus_m=round(z_focus, 6),
        vergence_deg=round(vergence_deg, 6),
        epipolar_error_deg=round(epipolar_err, 6),
        confirmed=True,
    )


def filter_trajectories_by_depth_shell(
    trajectories: dict[str, tuple[float, float, float]],
    z_focus_m: float,
    delta_z_m: float,
) -> tuple[dict[str, tuple[float, float, float]], list[str]]:
    if delta_z_m < 0.0:
        raise ValueError("delta_z_m must be non-negative.")
    z_min = z_focus_m - delta_z_m
    z_max = z_focus_m + delta_z_m

    gated_in: dict[str, tuple[float, float, float]] = {}
    pruned_ids: list[str] = []
    for traj_id, pos in trajectories.items():
        if z_min <= pos[2] <= z_max:
            gated_in[traj_id] = pos
        else:
            pruned_ids.append(traj_id)
    return gated_in, pruned_ids


def resolve_stereo_gaze(
    resolver,
    space,
    left_eye_rgb: tuple[float, float, float],
    right_eye_rgb: tuple[float, float, float],
    calibration_lut: dict[tuple[float, float], tuple[float, float, float]],
    candidate_trajectories: dict[str, tuple[float, float, float]] | None = None,
    delta_z_m: float = 0.15,
    ipd_m: float = 0.064,
    cone_half_angle_deg: float = 8.0,
    max_residual: float = 0.02,
):
    focus = triangulate_stereo_focus(
        left_eye_rgb=left_eye_rgb,
        right_eye_rgb=right_eye_rgb,
        lut=calibration_lut,
        ipd_m=ipd_m,
        max_residual=max_residual,
    )

    if not focus.confirmed:
        return {
            "confirmed": False,
            "active_seams": [],
            "allocated_voxels": 0,
            "z_focus_m": 0.0,
            "epipolar_error_deg": focus.epipolar_error_deg,
            "gated_trajectory_ids": [],
            "pruned_zero_write_ids": list(candidate_trajectories.keys()) if candidate_trajectories else [],
        }

    gated_in: dict[str, tuple[float, float, float]] = {}
    pruned_ids: list[str] = []
    if candidate_trajectories is not None:
        gated_in, pruned_ids = filter_trajectories_by_depth_shell(
            trajectories=candidate_trajectories,
            z_focus_m=focus.z_focus_m,
            delta_z_m=delta_z_m,
        )
        if not gated_in:
            return {
                "confirmed": True,
                "active_seams": [],
                "allocated_voxels": 0,
                "z_focus_m": focus.z_focus_m,
                "focal_point": (focus.x_m, focus.y_m, focus.z_focus_m),
                "gated_trajectory_ids": [],
                "pruned_zero_write_ids": pruned_ids,
            }

    norm = math.sqrt(focus.x_m ** 2 + focus.y_m ** 2 + focus.z_focus_m ** 2)
    cyclopean_dir = (focus.x_m / norm, focus.y_m / norm, focus.z_focus_m / norm)

    resolve_kwargs = {
        "space": space,
        "observer_origin": (0.0, 0.0, 0.0),
        "observer_direction": cyclopean_dir,
        "focal_point": (focus.x_m, focus.y_m, focus.z_focus_m),
        "cone_half_angle_deg": cone_half_angle_deg,
        "node_confirmed": True,
    }
    if candidate_trajectories is not None:
        resolve_kwargs["candidate_trajectories"] = gated_in

    result = resolver.resolve(**resolve_kwargs)
    return {
        **result,
        "z_focus_m": focus.z_focus_m,
        "focal_point": (focus.x_m, focus.y_m, focus.z_focus_m),
        "gated_trajectory_ids": list(gated_in.keys()),
        "pruned_zero_write_ids": pruned_ids,
    }
