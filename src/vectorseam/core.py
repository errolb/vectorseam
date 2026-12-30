from dataclasses import dataclass
import math
from typing import Dict, List, Sequence, Tuple

from .telemetry import (
    EnergyModelConfig,
    TelemetryLog,
    ThermalGovernor,
    ThermalGovernorConfig,
)


@dataclass
class VectorSeamConfig:
    tau_min: float = 0.20
    tau_max: float = 0.80
    p: float = 2.0
    q: float = 1.5
    r: float = 1.0
    gamma_min: float = 0.10
    k: float = 2.5
    delta: float = 0.20          # 20% hysteresis margin
    phi_min: float = 0.10        # Dark-room glyph floor
    delta_phi_max: float = 0.15  # Max fidelity change per tick
    n_min: int = 1               # Minimum focal Seam slot at lambda = 1.0
    n_max: int = 16              # Maximum active Seams in VectorSpace at lambda = 0.0


@dataclass
class SeamState:
    seam_id: str
    v: Tuple[float, ...]
    s: Tuple[float, ...]
    collision: float
    persistence: float
    phi: float
    active: bool


def inner_product(v: Sequence[float], s: Sequence[float]) -> float:
    if len(v) != len(s):
        raise ValueError(f"Dimension mismatch between v ({len(v)}) and s ({len(s)})")
    return sum(vi * si for vi, si in zip(v, s))


class SeamResolver:
    def __init__(self, config: VectorSeamConfig):
        self.cfg = config

    def thresholds(self, lam: float) -> Tuple[float, float]:
        lam = max(0.0, min(1.0, lam))
        tau_on = self.cfg.tau_min + (self.cfg.tau_max - self.cfg.tau_min) * (lam ** self.cfg.p)
        effective_delta = 0.0 if lam >= 1.0 else self.cfg.delta
        tau_off = (1.0 - effective_delta) * tau_on
        return tau_on, tau_off

    def decay_rate(self, lam: float) -> float:
        lam = max(0.0, min(1.0, lam))
        return self.cfg.gamma_min * math.exp(self.cfg.k * lam)

    def capacity_n(self, lam: float) -> int:
        lam = max(0.0, min(1.0, lam))
        if lam >= 1.0:
            return self.cfg.n_min
        scaled = round(self.cfg.n_max * ((1.0 - lam) ** self.cfg.r))
        return max(self.cfg.n_min, min(self.cfg.n_max, int(scaled)))

    def resolve_target_phi(self, collision: float, lam: float) -> float:
        lam = max(0.0, min(1.0, lam))
        energy_ceiling = (1.0 - lam) ** self.cfg.q
        attention_gain = collision / self.cfg.tau_max if self.cfg.tau_max > 0 else 0.0
        raw_target = energy_ceiling * attention_gain
        return max(self.cfg.phi_min, min(1.0, raw_target))

    def step_phi(self, prev_phi: float, target_phi: float) -> float:
        step_delta = max(
            -self.cfg.delta_phi_max,
            min(self.cfg.delta_phi_max, target_phi - prev_phi),
        )
        return prev_phi + step_delta


class VectorSpace:
    """
    Active VectorSpace registry (V_t).
    Enforces zero-write amnesia for pruned trajectories, bounded capacity |V_t| <= n(lambda_eff),
    closed-loop thermal feedback throttling, and per-tick thermal/energy telemetry logging.
    """

    def __init__(
        self,
        config: VectorSeamConfig | None = None,
        energy_config: EnergyModelConfig | None = None,
        thermal_config: ThermalGovernorConfig | None = None,
    ):
        self.cfg = config or VectorSeamConfig()
        e_cfg = energy_config or EnergyModelConfig()
        self.resolver = SeamResolver(self.cfg)
        self.telemetry = TelemetryLog(energy_cfg=e_cfg)
        self.governor = ThermalGovernor(config=thermal_config, energy_config=e_cfg)
        self._seams: Dict[str, SeamState] = {}

    @property
    def active_seams(self) -> Dict[str, SeamState]:
        return dict(self._seams)

    @property
    def current_lambda(self) -> float:
        if self.telemetry.records:
            return self.telemetry.records[-1].lam
        return self.governor.lambda_floor()

    def __len__(self) -> int:
        return len(self._seams)

    def __contains__(self, seam_id: str) -> bool:
        return seam_id in self._seams

    def tick(
        self,
        observations: Dict[str, Tuple[Sequence[float], Sequence[float]]],
        lam: float,
        dt: float = 1.0,
    ) -> Dict[str, SeamState]:
        base_lam = max(0.0, min(1.0, lam))
        eff_lam = self.governor.effective_lambda(base_lam)

        tau_on, tau_off = self.resolver.thresholds(eff_lam)
        gamma = self.resolver.decay_rate(eff_lam)
        max_n = self.resolver.capacity_n(eff_lam)

        candidates: List[SeamState] = []
        seen_ids = set()

        for seam_id, (v, s) in observations.items():
            seen_ids.add(seam_id)
            collision = inner_product(v, s)
            prev = self._seams.get(seam_id)
            was_active = prev is not None and prev.active

            if collision >= tau_on:
                active = True
                persistence = collision
            elif collision < tau_off:
                active = False
                persistence = 0.0
            else:
                active = was_active
                persistence = collision if active else 0.0

            if not active:
                continue

            prev_phi = prev.phi if prev is not None else 0.0
            target_phi = self.resolver.resolve_target_phi(collision, eff_lam)
            new_phi = self.resolver.step_phi(prev_phi, target_phi)

            candidates.append(
                SeamState(
                    seam_id=seam_id,
                    v=tuple(v),
                    s=tuple(s),
                    collision=collision,
                    persistence=persistence,
                    phi=new_phi,
                    active=True,
                )
            )

        for seam_id, prev in self._seams.items():
            if seam_id in seen_ids:
                continue
            if eff_lam >= 1.0:
                continue

            decayed_persistence = prev.persistence * math.exp(-gamma * dt)
            if decayed_persistence < tau_off:
                continue

            target_phi = self.resolver.resolve_target_phi(decayed_persistence, eff_lam)
            new_phi = self.resolver.step_phi(prev.phi, target_phi)
            candidates.append(
                SeamState(
                    seam_id=seam_id,
                    v=prev.v,
                    s=tuple(0.0 for _ in prev.s),
                    collision=0.0,
                    persistence=decayed_persistence,
                    phi=new_phi,
                    active=True,
                )
            )

        candidates.sort(key=lambda st: (st.collision, st.persistence), reverse=True)
        retained = candidates[:max_n]

        self._seams = {st.seam_id: st for st in retained}

        observed_total = len(seen_ids | set(self._seams.keys()))
        active_phis = [st.phi for st in retained]
        actual_energy_mj = (
            len(active_phis) * self.telemetry.energy_cfg.e_write_mj
            + sum(active_phis) * self.telemetry.energy_cfg.e_render_mj
        ) * dt
        temp_c = self.governor.update(actual_energy_mj=actual_energy_mj, dt=dt)

        self.telemetry.record_tick(
            lam=eff_lam,
            base_lam=base_lam,
            dt=dt,
            observed_count=observed_total,
            active_phis=active_phis,
            capacity_n=max_n,
            temperature_c=temp_c,
        )

        return self.active_seams
