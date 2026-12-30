from dataclasses import dataclass, field
from typing import Dict, List


@dataclass
class EnergyModelConfig:
    e_write_mj: float = 0.45           # Register/memory write cost per active Seam per tick (mJ)
    e_render_mj: float = 1.80          # Full-fidelity (Phi=1.0) spatial render cost per Seam per tick (mJ)
    thermal_deg_c_per_j: float = 0.12  # Thermal rise coefficient (deg C per Joule dissipated)


@dataclass
class ThermalGovernorConfig:
    enabled: bool = False
    t_ambient_c: float = 22.0          # Ambient / subterranean sink baseline temperature (deg C)
    t_knee_c: float = 28.0             # Soft threshold where thermal throttling begins (deg C)
    t_crit_c: float = 42.0             # Critical ceiling where lambda_thermal reaches 1.0 (deg C)
    cooling_rate: float = 0.05         # Passive thermal dissipation coefficient (1/s)
    alpha: float = 1.0                 # Thermal ramp exponent


class ThermalGovernor:
    """
    Closed-loop thermal feedback controller (RFC-0001 Section 7).
    Accumulates heat from active VectorSeam dissipation and pushes effective lambda upward
    to throttle spatial capacity (n), birth threshold (tau_on), fidelity (Phi), and voxel LOD.
    """

    def __init__(
        self,
        config: ThermalGovernorConfig | None = None,
        energy_config: EnergyModelConfig | None = None,
    ):
        self.cfg = config or ThermalGovernorConfig()
        self.energy_cfg = energy_config or EnergyModelConfig()
        self.temperature_c: float = self.cfg.t_ambient_c

    def lambda_floor(self) -> float:
        if not self.cfg.enabled:
            return 0.0
        if self.temperature_c <= self.cfg.t_knee_c:
            return 0.0
        span = self.cfg.t_crit_c - self.cfg.t_knee_c
        if span <= 0.0:
            return 1.0
        ratio = max(0.0, min(1.0, (self.temperature_c - self.cfg.t_knee_c) / span))
        return max(0.0, min(1.0, ratio ** self.cfg.alpha))

    def effective_lambda(self, base_lam: float) -> float:
        base_lam = max(0.0, min(1.0, base_lam))
        if not self.cfg.enabled:
            return base_lam
        return max(base_lam, self.lambda_floor())

    def update(self, actual_energy_mj: float, dt: float = 1.0) -> float:
        if not self.cfg.enabled:
            return self.temperature_c
        heat_gain_c = (actual_energy_mj / 1000.0) * self.energy_cfg.thermal_deg_c_per_j
        cooling_loss_c = (
            self.cfg.cooling_rate * (self.temperature_c - self.cfg.t_ambient_c) * dt
        )
        self.temperature_c = max(
            self.cfg.t_ambient_c,
            self.temperature_c + heat_gain_c - cooling_loss_c,
        )
        return self.temperature_c


@dataclass
class TickTelemetry:
    tick_index: int
    lam: float
    base_lam: float
    dt: float
    observed_count: int
    active_count: int
    pruned_count: int
    capacity_n: int
    mean_phi: float
    baseline_energy_mj: float
    actual_energy_mj: float
    saved_energy_mj: float
    savings_ratio: float
    thermal_avoided_deg_c: float
    temperature_c: float
    sparse_voxel_count: int = 0       # Crystallized cells only (pruned trajectories contribute 0)
    dense_voxel_count: int = 0        # Baseline if every observed trajectory were stored at full depth
    mean_voxel_depth: float = 0.0     # Mean octree LOD over active Seams (0 when none)
    sparse_voxel_bytes: int = 0
    dense_voxel_bytes: int = 0


@dataclass
class TelemetryLog:
    energy_cfg: EnergyModelConfig = field(default_factory=EnergyModelConfig)
    records: List[TickTelemetry] = field(default_factory=list)

    def record_tick(
        self,
        lam: float,
        dt: float,
        observed_count: int,
        active_phis: List[float],
        capacity_n: int,
        base_lam: float | None = None,
        temperature_c: float = 22.0,
        sparse_voxel_count: int = 0,
        dense_voxel_count: int = 0,
        mean_voxel_depth: float = 0.0,
        sparse_voxel_bytes: int = 0,
        dense_voxel_bytes: int = 0,
    ) -> TickTelemetry:
        active_count = len(active_phis)
        pruned_count = max(0, observed_count - active_count)
        mean_phi = (sum(active_phis) / active_count) if active_count > 0 else 0.0

        unit_full_cost = self.energy_cfg.e_write_mj + self.energy_cfg.e_render_mj
        baseline_mj = observed_count * unit_full_cost * dt

        actual_mj = (
            active_count * self.energy_cfg.e_write_mj
            + sum(active_phis) * self.energy_cfg.e_render_mj
        ) * dt

        saved_mj = max(0.0, baseline_mj - actual_mj)
        savings_ratio = (saved_mj / baseline_mj) if baseline_mj > 0.0 else 0.0
        thermal_avoided = (saved_mj / 1000.0) * self.energy_cfg.thermal_deg_c_per_j

        entry = TickTelemetry(
            tick_index=len(self.records),
            lam=lam,
            base_lam=lam if base_lam is None else base_lam,
            dt=dt,
            observed_count=observed_count,
            active_count=active_count,
            pruned_count=pruned_count,
            capacity_n=capacity_n,
            mean_phi=mean_phi,
            baseline_energy_mj=baseline_mj,
            actual_energy_mj=actual_mj,
            saved_energy_mj=saved_mj,
            savings_ratio=savings_ratio,
            thermal_avoided_deg_c=thermal_avoided,
            temperature_c=temperature_c,
            sparse_voxel_count=sparse_voxel_count,
            dense_voxel_count=dense_voxel_count,
            mean_voxel_depth=mean_voxel_depth,
            sparse_voxel_bytes=sparse_voxel_bytes,
            dense_voxel_bytes=dense_voxel_bytes,
        )
        self.records.append(entry)
        return entry

    @property
    def total_baseline_energy_mj(self) -> float:
        return sum(r.baseline_energy_mj for r in self.records)

    @property
    def total_actual_energy_mj(self) -> float:
        return sum(r.actual_energy_mj for r in self.records)

    @property
    def total_saved_energy_mj(self) -> float:
        return sum(r.saved_energy_mj for r in self.records)

    @property
    def total_thermal_avoided_deg_c(self) -> float:
        return sum(r.thermal_avoided_deg_c for r in self.records)

    @property
    def total_sparse_voxels(self) -> int:
        return sum(r.sparse_voxel_count for r in self.records)

    @property
    def total_dense_voxels(self) -> int:
        return sum(r.dense_voxel_count for r in self.records)

    @property
    def total_sparse_voxel_bytes(self) -> int:
        return sum(r.sparse_voxel_bytes for r in self.records)

    @property
    def total_dense_voxel_bytes(self) -> int:
        return sum(r.dense_voxel_bytes for r in self.records)

    @property
    def voxel_bytes_saved(self) -> int:
        return self.total_dense_voxel_bytes - self.total_sparse_voxel_bytes

    @property
    def cumulative_savings_ratio(self) -> float:
        base = self.total_baseline_energy_mj
        return (self.total_saved_energy_mj / base) if base > 0.0 else 0.0

    def summary(self) -> Dict[str, float | int]:
        peak_temp = max((r.temperature_c for r in self.records), default=22.0)
        final_lam = self.records[-1].lam if self.records else 0.0
        return {
            "ticks": len(self.records),
            "total_observed": sum(r.observed_count for r in self.records),
            "total_pruned": sum(r.pruned_count for r in self.records),
            "total_baseline_energy_mj": round(self.total_baseline_energy_mj, 6),
            "total_actual_energy_mj": round(self.total_actual_energy_mj, 6),
            "total_saved_energy_mj": round(self.total_saved_energy_mj, 6),
            "cumulative_savings_ratio": round(self.cumulative_savings_ratio, 6),
            "total_thermal_avoided_deg_c": round(self.total_thermal_avoided_deg_c, 6),
            "peak_temperature_c": round(peak_temp, 6),
            "final_effective_lambda": round(final_lam, 6),
            "total_sparse_voxels": self.total_sparse_voxels,
            "total_dense_voxels": self.total_dense_voxels,
            "total_sparse_voxel_bytes": self.total_sparse_voxel_bytes,
            "total_dense_voxel_bytes": self.total_dense_voxel_bytes,
            "voxel_bytes_saved": self.voxel_bytes_saved,
        }
