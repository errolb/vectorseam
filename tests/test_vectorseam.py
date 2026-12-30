import csv
import io
import math
import unittest
from contextlib import redirect_stdout
from vectorseam import (
    VectorSeamConfig,
    VectorSpace,
    EnergyModelConfig,
    ThermalGovernorConfig,
    run_lambda_sweep,
    format_markdown,
    format_csv,
)
from vectorseam.bench import main as bench_main


class TestVectorSeamSuite(unittest.TestCase):
    def setUp(self):
        self.cfg = VectorSeamConfig(
            tau_min=0.20,
            tau_max=0.80,
            p=2.0,
            q=1.5,
            r=1.0,
            gamma_min=0.10,
            k=2.5,
            delta=0.20,
            phi_min=0.10,
            delta_phi_max=0.15,
            n_min=1,
            n_max=8,
            voxel_max_depth=6,
            voxel_bytes=16,
        )
        self.space = VectorSpace(self.cfg)
        self.lam = 0.5  # tau_on = 0.35, tau_off = 0.28, n(0.5) = 4

    def test_zero_write_pruning_inside_deadband(self):
        """Unallocated trajectory entering [tau_off, tau_on) MUST NOT enter VectorSpace."""
        active = self.space.tick({"traj_a": ([0.6, 0.0], [0.5, 0.0])}, lam=self.lam)
        self.assertEqual(len(active), 0)
        self.assertNotIn("traj_a", self.space)

    def test_deadband_latching_and_eviction(self):
        """Once crystallized >= tau_on, jitter inside [tau_off, tau_on) MUST hold active without flicker."""
        active = self.space.tick({"traj_a": ([0.8, 0.0], [0.5, 0.0])}, lam=self.lam)
        self.assertIn("traj_a", active)
        self.assertGreaterEqual(active["traj_a"].phi, self.cfg.phi_min)

        for c in (0.34, 0.29, 0.33, 0.28):
            active = self.space.tick({"traj_a": ([c, 0.0], [1.0, 0.0])}, lam=self.lam)
            self.assertIn("traj_a", active, f"Flickered off at collision={c}")
            self.assertGreaterEqual(active["traj_a"].phi, self.cfg.phi_min)

        active = self.space.tick({"traj_a": ([0.27, 0.0], [1.0, 0.0])}, lam=self.lam)
        self.assertNotIn("traj_a", active)
        self.assertEqual(len(self.space), 0)

    def test_slew_rate_smoothing(self):
        """Fidelity Phi MUST step by at most delta_phi_max per tick."""
        prev_phi = 0.0
        for _ in range(4):
            active = self.space.tick({"focal": ([0.8, 0.0], [1.0, 0.0])}, lam=0.0)
            phi = active["focal"].phi
            self.assertAlmostEqual(phi - prev_phi, self.cfg.delta_phi_max, places=6)
            prev_phi = phi

        active = self.space.tick({"focal": ([0.20, 0.0], [1.0, 0.0])}, lam=0.0)
        self.assertAlmostEqual(prev_phi - active["focal"].phi, self.cfg.delta_phi_max, places=6)

    def test_n_capacity_budget_and_eviction(self):
        """VectorSpace cardinality |V_t| MUST never exceed n(lambda), keeping strongest collisions."""
        obs = {
            f"seam_{i}": ([0.40 + i * 0.05, 0.0], [1.0, 0.0])
            for i in range(6)
        }
        active = self.space.tick(obs, lam=0.5)
        self.assertEqual(len(active), 4)
        for kept in ("seam_2", "seam_3", "seam_4", "seam_5"):
            self.assertIn(kept, active)
        for evicted in ("seam_0", "seam_1"):
            self.assertNotIn(evicted, active)

    def test_survival_ceiling_collapses_n_and_deadband(self):
        """At lam = 1.0, n = n_min (1), deadband collapses, and loss of s evicts in 1 tick."""
        obs = {
            "primary": ([0.90, 0.0], [1.0, 0.0]),
            "secondary": ([0.85, 0.0], [1.0, 0.0]),
        }
        active = self.space.tick(obs, lam=1.0)
        self.assertEqual(len(active), 1)
        self.assertIn("primary", active)
        self.assertAlmostEqual(active["primary"].phi, self.cfg.phi_min, places=6)

        active = self.space.tick({"primary": ([0.79, 0.0], [1.0, 0.0])}, lam=1.0)
        self.assertEqual(len(active), 0)

    def test_temporal_decay_seam_shear(self):
        """When s withdraws, active Seam decays exponentially by gamma(lambda) until < tau_off."""
        self.space.tick({"linger": ([0.90, 0.0], [1.0, 0.0])}, lam=0.2)
        self.assertIn("linger", self.space)

        sheared = False
        for _ in range(30):
            active = self.space.tick({}, lam=0.2, dt=1.0)
            if "linger" not in active:
                sheared = True
                break
        self.assertTrue(sheared, "Seam failed to shear after attention withdrew")

    def test_multi_tick_telemetry_cumulative_savings_across_lambda(self):
        """Higher lambda profiles MUST yield strictly higher cumulative energy & thermal savings."""
        workload = {
            "focal": ([0.90, 0.0], [1.0, 0.0]),
            "mid_1": ([0.55, 0.0], [1.0, 0.0]),
            "mid_2": ([0.45, 0.0], [1.0, 0.0]),
            "periph_1": ([0.25, 0.0], [1.0, 0.0]),
            "periph_2": ([0.10, 0.0], [1.0, 0.0]),
        }

        profile_savings = {}
        for lam_profile in (0.0, 0.5, 1.0):
            vs = VectorSpace(self.cfg, EnergyModelConfig(e_write_mj=0.5, e_render_mj=2.0))
            for _ in range(10):
                vs.tick(workload, lam=lam_profile, dt=1.0)
            summary = vs.telemetry.summary()
            self.assertEqual(summary["ticks"], 10)
            self.assertEqual(summary["total_observed"], 50)
            self.assertGreater(summary["total_saved_energy_mj"], 0.0)
            self.assertGreater(summary["total_thermal_avoided_deg_c"], 0.0)
            profile_savings[lam_profile] = summary["total_saved_energy_mj"]

        self.assertLess(profile_savings[0.0], profile_savings[0.5])
        self.assertLess(profile_savings[0.5], profile_savings[1.0])

    def test_adaptive_thermal_feedback_throttles_lambda_and_capacity(self):
        """Rising cumulative heat MUST automatically push effective lambda upward and shed load."""
        e_cfg = EnergyModelConfig(e_write_mj=50.0, e_render_mj=200.0, thermal_deg_c_per_j=2.0)
        t_cfg = ThermalGovernorConfig(
            enabled=True,
            t_ambient_c=22.0,
            t_knee_c=24.0,
            t_crit_c=32.0,
            cooling_rate=0.01,
            alpha=1.0,
        )
        vs = VectorSpace(self.cfg, energy_config=e_cfg, thermal_config=t_cfg)

        heavy_obs = {
            f"seam_{i}": ([0.45 + i * 0.06, 0.0], [1.0, 0.0])
            for i in range(8)
        }

        for _ in range(15):
            vs.tick(heavy_obs, lam=0.0, dt=1.0)

        first_rec = vs.telemetry.records[0]
        last_rec = vs.telemetry.records[-1]

        self.assertAlmostEqual(first_rec.lam, 0.0, places=6)
        self.assertEqual(first_rec.active_count, 8)
        self.assertGreater(last_rec.temperature_c, t_cfg.t_knee_c)
        self.assertGreater(last_rec.lam, 0.25)
        self.assertLess(last_rec.active_count, first_rec.active_count)

    def test_cli_benchmark_custom_thermal_and_energy_flags(self):
        """vectorseam-bench MUST apply --t-knee, --t-crit, --cooling-rate, --e-write, and --e-render flags."""
        rows = run_lambda_sweep(lambdas=[0.0, 0.5, 1.0], ticks=20, trajectories=16)
        self.assertEqual(len(rows), 3)
        self.assertLess(rows[0].saved_energy_mj, rows[1].saved_energy_mj)
        self.assertLess(rows[1].saved_energy_mj, rows[2].saved_energy_mj)

        self.assertGreater(rows[0].mean_voxel_depth, rows[2].mean_voxel_depth)
        self.assertGreater(rows[0].total_sparse_voxels, rows[2].total_sparse_voxels)
        self.assertLess(rows[0].total_sparse_voxels, rows[0].total_dense_voxels)
        self.assertEqual(
            rows[0].voxel_bytes_saved,
            rows[0].dense_voxel_bytes - rows[0].sparse_voxel_bytes,
        )

        md = format_markdown(rows)
        md_lines = md.splitlines()
        self.assertEqual(len(md_lines), 5)
        self.assertTrue(md_lines[0].startswith("| lambda_base |"))
        self.assertIn("Mean LOD", md_lines[0])
        self.assertIn("Sparse Vox", md_lines[0])
        self.assertIn("Vox Saved (B)", md_lines[0])

        buf_csv = io.StringIO()
        with redirect_stdout(buf_csv):
            rc_csv = bench_main(
                [
                    "--lambdas", "0.0,1.0",
                    "--ticks", "25",
                    "--trajectories", "20",
                    "--thermal-feedback",
                    "--t-knee", "22.05",
                    "--t-crit", "23.00",
                    "--cooling-rate", "0.001",
                    "--e-write", "15.0",
                    "--e-render", "60.0",
                    "--voxel-depth", "5",
                    "--voxel-bytes", "8",
                    "--format", "csv",
                ]
            )
        self.assertEqual(rc_csv, 0)
        parsed = list(csv.reader(io.StringIO(buf_csv.getvalue())))
        self.assertEqual(len(parsed), 3)
        header = parsed[0]
        row_zero = dict(zip(header, parsed[1]))
        self.assertEqual(float(row_zero["lambda_base"]), 0.0)
        self.assertGreater(float(row_zero["lambda_eff"]), 0.0)
        self.assertGreater(float(row_zero["peak_temp_c"]), 22.05)
        d_max = 5
        voxel_bytes = 8
        dense = int(row_zero["total_dense_voxels"])
        sparse = int(row_zero["total_sparse_voxels"])
        self.assertEqual(dense, int(row_zero["total_observed"]) * (8 ** d_max))
        self.assertLess(sparse, dense)
        self.assertEqual(int(row_zero["sparse_voxel_bytes"]), sparse * voxel_bytes)
        self.assertEqual(int(row_zero["dense_voxel_bytes"]), dense * voxel_bytes)
        self.assertEqual(int(row_zero["voxel_bytes_saved"]), (dense - sparse) * voxel_bytes)

    def test_zero_voxel_allocation_outside_observer_gates(self):
        """Trajectories outside the observer gate allocate 0 voxels and leave no residual cells."""
        d_max = self.cfg.voxel_max_depth
        full_cells = 8 ** d_max

        active = self.space.tick(
            {
                "outside": ([0.10, 0.0], [1.0, 0.0]),
                "deadband": ([0.30, 0.0], [1.0, 0.0]),
                "dark_gate": ([1.0, 0.0], [0.0, 0.0]),
            },
            lam=self.lam,
        )
        self.assertEqual(len(active), 0)
        self.assertEqual(len(self.space), 0)
        rec = self.space.telemetry.records[-1]
        self.assertEqual(rec.sparse_voxel_count, 0)
        self.assertEqual(rec.sparse_voxel_bytes, 0)
        self.assertEqual(rec.mean_voxel_depth, 0.0)
        self.assertEqual(rec.dense_voxel_count, 3 * full_cells)
        self.assertEqual(rec.dense_voxel_bytes, rec.dense_voxel_count * self.cfg.voxel_bytes)
        summary = self.space.telemetry.summary()
        self.assertEqual(summary["total_sparse_voxels"], 0)
        self.assertEqual(summary["voxel_bytes_saved"], summary["total_dense_voxel_bytes"])

        active = self.space.tick({"focal": ([0.90, 0.0], [1.0, 0.0])}, lam=self.lam)
        self.assertGreater(active["focal"].voxel_count, 0)
        active = self.space.tick({"focal": ([0.10, 0.0], [1.0, 0.0])}, lam=self.lam)
        self.assertNotIn("focal", active)
        cleared = self.space.telemetry.records[-1]
        self.assertEqual(cleared.sparse_voxel_count, 0)
        self.assertEqual(cleared.mean_voxel_depth, 0.0)

        crowded = {
            f"seam_{i}": ([0.40 + i * 0.05, 0.0], [1.0, 0.0])
            for i in range(6)
        }
        active = self.space.tick(crowded, lam=self.lam)
        self.assertEqual(len(active), 4)
        sheared = self.space.telemetry.records[-1]
        self.assertEqual(sheared.sparse_voxel_count, sum(st.voxel_count for st in active.values()))
        self.assertEqual(sheared.dense_voxel_count, 6 * full_cells)
        self.assertLess(sheared.sparse_voxel_count, sheared.dense_voxel_count)

    def test_phi_coupled_voxel_lod_scaling(self):
        """Octree depth and cell count scale directly with observer fidelity Phi."""
        d_max = self.cfg.voxel_max_depth
        depths = []
        counts = []
        for _ in range(8):
            active = self.space.tick({"focal": ([0.80, 0.0], [1.0, 0.0])}, lam=0.0)
            seam = active["focal"]
            expected = _expected_voxel_depth(seam.phi, d_max)
            self.assertEqual(seam.voxel_depth, expected)
            self.assertEqual(seam.voxel_count, 8 ** expected)
            self.assertGreaterEqual(seam.voxel_depth, 1)
            depths.append(seam.voxel_depth)
            counts.append(seam.voxel_count)
            rec = self.space.telemetry.records[-1]
            self.assertEqual(rec.sparse_voxel_count, seam.voxel_count)
            self.assertEqual(rec.dense_voxel_count, 8 ** d_max)
            self.assertAlmostEqual(rec.mean_voxel_depth, float(seam.voxel_depth), places=6)

        self.assertLess(depths[0], depths[-1])
        self.assertLess(counts[0], counts[-1])
        for earlier, later in zip(depths, depths[1:]):
            self.assertLessEqual(earlier, later)
        self.assertEqual(depths[-1], d_max)
        self.assertEqual(counts[-1], 8 ** d_max)

        ceiling = VectorSpace(self.cfg)
        dark = ceiling.tick({"focal": ([0.95, 0.0], [1.0, 0.0])}, lam=1.0)
        dark_depth = _expected_voxel_depth(dark["focal"].phi, d_max)
        self.assertAlmostEqual(dark["focal"].phi, self.cfg.phi_min, places=6)
        self.assertEqual(dark["focal"].voxel_depth, dark_depth)
        self.assertEqual(dark["focal"].voxel_count, 8 ** dark_depth)
        self.assertLess(dark["focal"].voxel_depth, depths[-1])
        self.assertLess(dark["focal"].voxel_count, counts[-1])

    def test_thermal_throttling_reduces_voxel_resolution(self):
        """When ThermalGovernor raises lambda_eff, voxel octree depth and cell count fall."""
        e_cfg = EnergyModelConfig(e_write_mj=0.01, e_render_mj=0.01, thermal_deg_c_per_j=10.0)
        t_cfg = ThermalGovernorConfig(
            enabled=True,
            t_ambient_c=22.0,
            t_knee_c=23.0,
            t_crit_c=33.0,
            cooling_rate=0.0,
            alpha=1.0,
        )
        vs = VectorSpace(self.cfg, energy_config=e_cfg, thermal_config=t_cfg)
        obs = {"focal": ([0.95, 0.0], [1.0, 0.0])}

        for _ in range(10):
            vs.tick(obs, lam=0.0, dt=1.0)

        crystallized = vs.active_seams["focal"]
        self.assertAlmostEqual(vs.telemetry.records[-1].lam, 0.0, places=6)
        self.assertAlmostEqual(crystallized.phi, 1.0, places=6)
        self.assertEqual(crystallized.voxel_depth, self.cfg.voxel_max_depth)
        self.assertEqual(crystallized.voxel_count, 8 ** self.cfg.voxel_max_depth)
        cool_depth = crystallized.voxel_depth
        cool_count = crystallized.voxel_count

        e_cfg.e_write_mj = 250.0
        e_cfg.e_render_mj = 750.0
        for _ in range(10):
            vs.tick(obs, lam=0.0, dt=1.0)

        throttled = vs.active_seams["focal"]
        last = vs.telemetry.records[-1]
        self.assertGreater(last.temperature_c, t_cfg.t_knee_c)
        self.assertGreater(last.lam, 0.5)
        self.assertLess(throttled.voxel_depth, cool_depth)
        self.assertLess(throttled.voxel_count, cool_count)
        self.assertEqual(throttled.voxel_depth, _expected_voxel_depth(throttled.phi, self.cfg.voxel_max_depth))
        self.assertEqual(throttled.voxel_count, 8 ** throttled.voxel_depth)
        self.assertLess(last.sparse_voxel_count, cool_count)
        self.assertLess(throttled.phi, 1.0)


def _expected_voxel_depth(phi: float, d_max: int) -> int:
    """RFC-0001 octree depth: 0 at Phi <= 0, else ceil(Phi * d_max) clamped to 1..d_max."""
    if phi <= 0.0 or d_max <= 0:
        return 0
    return max(1, min(d_max, math.ceil(phi * d_max)))


if __name__ == "__main__":
    unittest.main()
