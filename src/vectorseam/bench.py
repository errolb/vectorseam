import argparse
import csv
import io
import math
import random
import sys
from dataclasses import dataclass
from typing import Dict, Iterable, List, Sequence, Tuple

from .core import VectorSeamConfig, VectorSpace
from .telemetry import EnergyModelConfig, ThermalGovernorConfig


DEFAULT_LAMBDAS: Tuple[float, ...] = (0.0, 0.25, 0.50, 0.75, 1.0)


@dataclass
class BenchmarkRow:
    lam: float
    final_eff_lam: float
    tau_on: float
    tau_off: float
    gamma: float
    capacity_n: int
    ticks: int
    total_observed: int
    total_pruned: int
    prune_rate_pct: float
    mean_active_seams: float
    mean_phi: float
    baseline_energy_mj: float
    actual_energy_mj: float
    saved_energy_mj: float
    savings_pct: float
    thermal_avoided_deg_c: float
    peak_temp_c: float
    mean_voxel_depth: float
    total_sparse_voxels: int
    total_dense_voxels: int
    sparse_voxel_bytes: int
    dense_voxel_bytes: int
    voxel_bytes_saved: int


def generate_synthetic_workload(
    ticks: int,
    trajectories: int,
    seed: int = 42,
) -> List[Dict[str, Tuple[Tuple[float, float], Tuple[float, float]]]]:
    rng = random.Random(seed)
    base_strengths = []
    for i in range(trajectories):
        if i == 0:
            base_strengths.append(0.92)
        elif i < max(2, trajectories // 6):
            base_strengths.append(rng.uniform(0.55, 0.85))
        elif i < max(4, trajectories // 2):
            base_strengths.append(rng.uniform(0.22, 0.52))
        else:
            base_strengths.append(rng.uniform(0.02, 0.22))

    timeline: List[Dict[str, Tuple[Tuple[float, float], Tuple[float, float]]]] = []
    for t in range(ticks):
        obs: Dict[str, Tuple[Tuple[float, float], Tuple[float, float]]] = {}
        for i, base in enumerate(base_strengths):
            wave = 0.06 * math.sin(0.25 * t + i * 0.7)
            jitter = rng.uniform(-0.03, 0.03)
            strength = max(0.0, min(1.0, base + wave + jitter))
            if i > 0 and (t + i) % 17 == 0:
                continue
            obs[f"traj_{i:03d}"] = ((strength, 0.0), (1.0, 0.0))
        timeline.append(obs)
    return timeline


def run_lambda_sweep(
    lambdas: Sequence[float] = DEFAULT_LAMBDAS,
    ticks: int = 60,
    trajectories: int = 32,
    dt: float = 1.0,
    seed: int = 42,
    config: VectorSeamConfig | None = None,
    energy_config: EnergyModelConfig | None = None,
    thermal_config: ThermalGovernorConfig | None = None,
) -> List[BenchmarkRow]:
    cfg = config or VectorSeamConfig()
    e_cfg = energy_config or EnergyModelConfig()
    t_cfg = thermal_config or ThermalGovernorConfig()
    workload = generate_synthetic_workload(ticks=ticks, trajectories=trajectories, seed=seed)

    rows: List[BenchmarkRow] = []
    for raw_lam in lambdas:
        lam = max(0.0, min(1.0, float(raw_lam)))
        space = VectorSpace(config=cfg, energy_config=e_cfg, thermal_config=t_cfg)

        for obs in workload:
            space.tick(obs, lam=lam, dt=dt)

        records = space.telemetry.records
        final_lam = records[-1].lam if records else lam
        tau_on, tau_off = space.resolver.thresholds(final_lam)
        gamma = space.resolver.decay_rate(final_lam)
        cap_n = space.resolver.capacity_n(final_lam)

        total_obs = sum(r.observed_count for r in records)
        total_pruned = sum(r.pruned_count for r in records)
        prune_rate = (100.0 * total_pruned / total_obs) if total_obs > 0 else 0.0
        mean_active = (sum(r.active_count for r in records) / len(records)) if records else 0.0
        active_ticks = [r.mean_phi for r in records if r.active_count > 0]
        mean_phi = (sum(active_ticks) / len(active_ticks)) if active_ticks else 0.0

        base_mj = space.telemetry.total_baseline_energy_mj
        act_mj = space.telemetry.total_actual_energy_mj
        sav_mj = space.telemetry.total_saved_energy_mj
        sav_pct = (100.0 * sav_mj / base_mj) if base_mj > 0.0 else 0.0
        therm_c = space.telemetry.total_thermal_avoided_deg_c
        peak_temp = max((r.temperature_c for r in records), default=t_cfg.t_ambient_c)
        active_samples = sum(r.active_count for r in records)
        mean_lod = (
            sum(r.mean_voxel_depth * r.active_count for r in records) / active_samples
            if active_samples
            else 0.0
        )
        total_sparse = space.telemetry.total_sparse_voxels
        total_dense = space.telemetry.total_dense_voxels
        sparse_bytes = space.telemetry.total_sparse_voxel_bytes
        dense_bytes = space.telemetry.total_dense_voxel_bytes

        rows.append(
            BenchmarkRow(
                lam=lam,
                final_eff_lam=final_lam,
                tau_on=tau_on,
                tau_off=tau_off,
                gamma=gamma,
                capacity_n=cap_n,
                ticks=len(records),
                total_observed=total_obs,
                total_pruned=total_pruned,
                prune_rate_pct=prune_rate,
                mean_active_seams=mean_active,
                mean_phi=mean_phi,
                baseline_energy_mj=base_mj,
                actual_energy_mj=act_mj,
                saved_energy_mj=sav_mj,
                savings_pct=sav_pct,
                thermal_avoided_deg_c=therm_c,
                peak_temp_c=peak_temp,
                mean_voxel_depth=mean_lod,
                total_sparse_voxels=total_sparse,
                total_dense_voxels=total_dense,
                sparse_voxel_bytes=sparse_bytes,
                dense_voxel_bytes=dense_bytes,
                voxel_bytes_saved=dense_bytes - sparse_bytes,
            )
        )
    return rows


def format_markdown(rows: Iterable[BenchmarkRow]) -> str:
    headers = [
        "lambda_base",
        "lambda_eff",
        "tau_on",
        "tau_off",
        "gamma",
        "n_cap",
        "Pruned (%)",
        "Mean |V|",
        "Mean Phi",
        "Baseline (mJ)",
        "Actual (mJ)",
        "Saved (mJ)",
        "Savings (%)",
        "Peak Temp (C)",
        "Mean LOD",
        "Sparse Vox",
        "Dense Vox",
        "Vox Saved (B)",
    ]
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---:"] * len(headers)) + " |",
    ]
    for r in rows:
        cells = [
            f"{r.lam:.2f}",
            f"{r.final_eff_lam:.2f}",
            f"{r.tau_on:.3f}",
            f"{r.tau_off:.3f}",
            f"{r.gamma:.3f}",
            f"{r.capacity_n}",
            f"{r.prune_rate_pct:.1f}%",
            f"{r.mean_active_seams:.2f}",
            f"{r.mean_phi:.3f}",
            f"{r.baseline_energy_mj:.2f}",
            f"{r.actual_energy_mj:.2f}",
            f"{r.saved_energy_mj:.2f}",
            f"{r.savings_pct:.1f}%",
            f"{r.peak_temp_c:.2f}",
            f"{r.mean_voxel_depth:.2f}",
            f"{r.total_sparse_voxels}",
            f"{r.total_dense_voxels}",
            f"{r.voxel_bytes_saved}",
        ]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def format_csv(rows: Iterable[BenchmarkRow]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(
        [
            "lambda_base",
            "lambda_eff",
            "tau_on",
            "tau_off",
            "gamma",
            "capacity_n",
            "ticks",
            "total_observed",
            "total_pruned",
            "prune_rate_pct",
            "mean_active_seams",
            "mean_phi",
            "baseline_energy_mj",
            "actual_energy_mj",
            "saved_energy_mj",
            "savings_pct",
            "thermal_avoided_deg_c",
            "peak_temp_c",
            "mean_voxel_depth",
            "total_sparse_voxels",
            "total_dense_voxels",
            "sparse_voxel_bytes",
            "dense_voxel_bytes",
            "voxel_bytes_saved",
        ]
    )
    for r in rows:
        writer.writerow(
            [
                f"{r.lam:.4f}",
                f"{r.final_eff_lam:.4f}",
                f"{r.tau_on:.6f}",
                f"{r.tau_off:.6f}",
                f"{r.gamma:.6f}",
                r.capacity_n,
                r.ticks,
                r.total_observed,
                r.total_pruned,
                f"{r.prune_rate_pct:.4f}",
                f"{r.mean_active_seams:.4f}",
                f"{r.mean_phi:.6f}",
                f"{r.baseline_energy_mj:.6f}",
                f"{r.actual_energy_mj:.6f}",
                f"{r.saved_energy_mj:.6f}",
                f"{r.savings_pct:.4f}",
                f"{r.thermal_avoided_deg_c:.6f}",
                f"{r.peak_temp_c:.4f}",
                f"{r.mean_voxel_depth:.6f}",
                r.total_sparse_voxels,
                r.total_dense_voxels,
                r.sparse_voxel_bytes,
                r.dense_voxel_bytes,
                r.voxel_bytes_saved,
            ]
        )
    return buf.getvalue().rstrip("\n")


def parse_lambdas(raw: str) -> List[float]:
    values = [float(item.strip()) for item in raw.split(",") if item.strip()]
    if not values:
        raise argparse.ArgumentTypeError("At least one lambda value is required.")
    return values


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="vectorseam-bench",
        description=(
            "Run multi-tick VectorSeam thermal, energy, and sparse-voxel benchmark sweeps "
            "across lambda profiles."
        ),
    )
    parser.add_argument(
        "--lambdas",
        type=parse_lambdas,
        default=list(DEFAULT_LAMBDAS),
        help="Comma-separated lambda profiles in [0.0, 1.0] (default: 0.0,0.25,0.5,0.75,1.0)",
    )
    parser.add_argument("--ticks", type=int, default=60, help="Number of simulation ticks (default: 60)")
    parser.add_argument(
        "--trajectories",
        type=int,
        default=32,
        help="Number of candidate spatial trajectories per tick (default: 32)",
    )
    parser.add_argument("--dt", type=float, default=1.0, help="Time step per tick in seconds (default: 1.0)")
    parser.add_argument("--seed", type=int, default=42, help="Deterministic RNG seed (default: 42)")
    parser.add_argument(
        "--thermal-feedback",
        action="store_true",
        help="Enable closed-loop ThermalGovernor feedback to dynamically push lambda upward under heat load",
    )
    parser.add_argument(
        "--t-knee",
        type=float,
        default=28.0,
        help="Soft temperature threshold (deg C) where thermal throttling starts (default: 28.0)",
    )
    parser.add_argument(
        "--t-crit",
        type=float,
        default=42.0,
        help="Critical temperature ceiling (deg C) where lambda_thermal reaches 1.0 (default: 42.0)",
    )
    parser.add_argument(
        "--cooling-rate",
        type=float,
        default=0.05,
        help="Passive thermal dissipation rate (1/s) toward ambient sink (default: 0.05)",
    )
    parser.add_argument(
        "--e-write",
        type=float,
        default=0.45,
        help="Register/memory write energy cost per active Seam per tick in mJ (default: 0.45)",
    )
    parser.add_argument(
        "--e-render",
        type=float,
        default=1.80,
        help="Full-fidelity (Phi=1.0) render energy cost per Seam per tick in mJ (default: 1.80)",
    )
    parser.add_argument(
        "--voxel-depth",
        type=int,
        default=6,
        help="Full-fidelity octree depth d_max; active LOD is ceil(Phi * d_max) (default: 6)",
    )
    parser.add_argument(
        "--voxel-bytes",
        type=int,
        default=16,
        help="Bytes per quantized voxel cell, used for sparse vs dense memory (default: 16)",
    )
    parser.add_argument(
        "--format",
        choices=("markdown", "csv"),
        default="markdown",
        help="Output table format: markdown or csv (default: markdown)",
    )

    args = parser.parse_args(argv)
    if args.t_crit < args.t_knee:
        parser.error("--t-crit must be greater than or equal to --t-knee")
    if args.voxel_depth < 1:
        parser.error("--voxel-depth must be >= 1")
    if args.voxel_bytes < 1:
        parser.error("--voxel-bytes must be >= 1")

    e_cfg = EnergyModelConfig(
        e_write_mj=args.e_write,
        e_render_mj=args.e_render,
    )
    t_cfg = ThermalGovernorConfig(
        enabled=args.thermal_feedback,
        t_knee_c=args.t_knee,
        t_crit_c=args.t_crit,
        cooling_rate=args.cooling_rate,
    )
    rows = run_lambda_sweep(
        lambdas=args.lambdas,
        ticks=args.ticks,
        trajectories=args.trajectories,
        dt=args.dt,
        seed=args.seed,
        config=VectorSeamConfig(
            voxel_max_depth=args.voxel_depth,
            voxel_bytes=args.voxel_bytes,
        ),
        energy_config=e_cfg,
        thermal_config=t_cfg,
    )
    if args.format == "csv":
        print(format_csv(rows))
    else:
        print(format_markdown(rows))
    return 0


if __name__ == "__main__":
    sys.exit(main())
