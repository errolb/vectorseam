import math
import unittest

from vectorseam.glasses_optics import (
    OpticalStackConfig,
    angular_resolution_deg,
    build_calibration_lut,
    filter_trajectories_by_depth_shell,
    resolve_stereo_gaze,
    simulate_ray,
    triangulate_stereo_focus,
    world_point_to_stereo_angles,
)


class _DummyResolver:
    def __init__(self):
        self.calls = []

    def resolve(self, **kwargs):
        self.calls.append(kwargs)
        gated = kwargs.get("candidate_trajectories", {})
        return {
            "confirmed": True,
            "active_seams": list(gated.keys()) or ["seam_1"],
            "allocated_voxels": 8 * max(1, len(gated)),
        }


class TestGlassesDepthGatedStereo(unittest.TestCase):
    def test_angular_resolution_formula_and_scaling(self):
        base = OpticalStackConfig(layers=3, pitch_um=120.0, dz_um=400.0, bounces=1)
        expected_deg = math.degrees(math.atan(120.0 / (3 * 400.0)))
        self.assertAlmostEqual(angular_resolution_deg(base), expected_deg, places=6)

        reflective = OpticalStackConfig(layers=3, pitch_um=120.0, dz_um=400.0, bounces=2)
        self.assertLess(angular_resolution_deg(reflective), angular_resolution_deg(base))

    def test_depth_shell_prunes_foreground_and_background_zero_write(self):
        trajectories = {
            "near_occluder": (0.01, 0.0, 0.25),
            "in_focus_target": (0.04, -0.02, 0.55),
            "far_background": (0.05, 0.01, 1.80),
        }
        gated_in, pruned = filter_trajectories_by_depth_shell(trajectories, z_focus_m=0.55, delta_z_m=0.10)
        self.assertEqual(list(gated_in.keys()), ["in_focus_target"])
        self.assertEqual(set(pruned), {"near_occluder", "far_background"})

    def test_resolve_stereo_gaze_gates_by_depth_shell(self):
        cfg = OpticalStackConfig(layers=3, pitch_um=120.0, dz_um=400.0, bounces=2)
        ipd = 0.064
        target = (0.04, -0.02, 0.55)

        left_ang, right_ang = world_point_to_stereo_angles(*target, ipd_m=ipd)
        lut = build_calibration_lut(cfg, [left_ang, right_ang])
        left_rgb = simulate_ray(*left_ang, cfg)
        right_rgb = simulate_ray(*right_ang, cfg)

        trajectories = {
            "foreground_noise": (0.02, 0.0, 0.20),
            "focal_object": target,
            "wall_background": (0.10, 0.0, 2.40),
        }

        resolver = _DummyResolver()
        res = resolve_stereo_gaze(
            resolver=resolver,
            space=None,
            left_eye_rgb=left_rgb,
            right_eye_rgb=right_rgb,
            calibration_lut=lut,
            candidate_trajectories=trajectories,
            delta_z_m=0.12,
            ipd_m=ipd,
        )

        self.assertTrue(res["confirmed"])
        self.assertEqual(res["gated_trajectory_ids"], ["focal_object"])
        self.assertEqual(set(res["pruned_zero_write_ids"]), {"foreground_noise", "wall_background"})
        self.assertEqual(res["allocated_voxels"], 8)
        self.assertEqual(len(resolver.calls), 1)
        self.assertEqual(list(resolver.calls[0]["candidate_trajectories"].keys()), ["focal_object"])

    def test_empty_depth_shell_short_circuits_with_zero_writes(self):
        cfg = OpticalStackConfig(layers=3, pitch_um=120.0, dz_um=400.0, bounces=2)
        ipd = 0.064
        target = (0.0, 0.0, 0.50)

        left_ang, right_ang = world_point_to_stereo_angles(*target, ipd_m=ipd)
        lut = build_calibration_lut(cfg, [left_ang, right_ang])
        left_rgb = simulate_ray(*left_ang, cfg)
        right_rgb = simulate_ray(*right_ang, cfg)

        trajectories = {
            "far_item": (0.0, 0.0, 3.00),
        }

        resolver = _DummyResolver()
        res = resolve_stereo_gaze(
            resolver=resolver,
            space=None,
            left_eye_rgb=left_rgb,
            right_eye_rgb=right_rgb,
            calibration_lut=lut,
            candidate_trajectories=trajectories,
            delta_z_m=0.10,
            ipd_m=ipd,
        )

        self.assertTrue(res["confirmed"])
        self.assertEqual(res["allocated_voxels"], 0)
        self.assertEqual(res["gated_trajectory_ids"], [])
        self.assertEqual(res["pruned_zero_write_ids"], ["far_item"])
        self.assertEqual(len(resolver.calls), 0)

    def test_divergent_rays_fail_closed(self):
        cfg = OpticalStackConfig(layers=3, pitch_um=120.0, dz_um=400.0, bounces=2)
        left_ang = (-5.0, 0.0)
        right_ang = (5.0, 0.0)
        lut = build_calibration_lut(cfg, [left_ang, right_ang])

        focus = triangulate_stereo_focus(
            simulate_ray(*left_ang, cfg),
            simulate_ray(*right_ang, cfg),
            lut,
        )
        self.assertFalse(focus.confirmed)


if __name__ == "__main__":
    unittest.main()
