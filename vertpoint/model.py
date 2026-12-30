"""
vertpoint Reference Model (model.py)
Minimal simulation of diffractive focal-shell gating, Schmitt-trigger hysteresis,
zero-write pruning, and closed-loop thermal lambda scaling.
"""

from dataclasses import dataclass, field
import math
from typing import Dict, List, Tuple


@dataclass
class VertexState:
    vertex_id: str
    vector: Tuple[float, float, float]
    seem: float = 0.0
    crystallized: bool = False
    z_phase: float = 0.0


@dataclass
class VertpointConfig:
    tau_on_base: float = 0.55
    tau_off_base: float = 0.30
    k_tau: float = 0.35
    gamma_base: float = 0.08
    k_gamma: float = 0.15
    slew_max: float = 0.25
    n_max: int = 32
    focal_shell: Tuple[float, float] = (0.3, 2.5)  # meters
    e_write: float = 1.2e-6  # Joules per register write
    e_render: float = 0.4e-6  # Joules per active vertex per tick
    t_ambient: float = 31.0
    t_knee: float = 36.5
    t_crit: float = 39.0
    cooling_rate: float = 0.05


class VertpointEngine:
    def __init__(self, config: VertpointConfig | None = None):
        self.cfg = config or VertpointConfig()
        self.lam: float = 0.2
        self.temp: float = self.cfg.t_ambient
        self.vertices: Dict[str, VertexState] = {}
        self.total_writes: int = 0
        self.total_zero_write_drops: int = 0
        self.total_energy_j: float = 0.0

    def thresholds(self) -> Tuple[float, float, float, int]:
        tau_on = min(0.98, self.cfg.tau_on_base + self.cfg.k_tau * self.lam)
        tau_off = min(tau_on - 0.05, self.cfg.tau_off_base + 0.5 * self.cfg.k_tau * self.lam)
        gamma = self.cfg.gamma_base + self.cfg.k_gamma * self.lam
        capacity = max(1, int(self.cfg.n_max * (1.0 - 0.75 * self.lam)))
        return tau_on, tau_off, gamma, capacity

    def in_focal_shell(self, vector: Tuple[float, float, float]) -> bool:
        depth = vector[2]
        return self.cfg.focal_shell[0] <= depth <= self.cfg.focal_shell[1]

    def fold_z_phase(self, depth: float) -> float:
        d_min, d_max = self.cfg.focal_shell
        norm = max(0.0, min(1.0, (depth - d_min) / max(1e-6, d_max - d_min)))
        return norm * 2.0 * math.pi

    def step(self, observations: Dict[str, Tuple[Tuple[float, float, float], float]]) -> Dict[str, float]:
        """
        observations: mapping of locus_id -> ((theta_x, theta_y, depth_z), attention_input)
        """
        tau_on, tau_off, gamma, capacity = self.thresholds()
        writes_this_tick = 0

        # 1. Decay existing tracked loci
        for v in list(self.vertices.values()):
            if v.vertex_id not in observations:
                v.seem = max(0.0, v.seem - gamma)
                if v.crystallized and v.seem < tau_off:
                    v.crystallized = False
                if not v.crystallized and v.seem == 0.0:
                    del self.vertices[v.vertex_id]

        # 2. Process diffractive optical rays passing focal-shell gate
        for locus_id, (vec, attn) in observations.items():
            if not self.in_focal_shell(vec):
                self.total_zero_write_drops += 1
                continue

            if locus_id not in self.vertices:
                if len(self.vertices) >= capacity:
                    self.total_zero_write_drops += 1
                    continue
                self.vertices[locus_id] = VertexState(vertex_id=locus_id, vector=vec)

            v = self.vertices[locus_id]
            v.vector = vec
            delta = max(-self.cfg.slew_max, min(self.cfg.slew_max, attn - gamma))
            v.seem = max(0.0, min(1.0, v.seem + delta))

            # Schmitt-trigger hysteresis + zero-write gate
            if not v.crystallized:
                if v.seem >= tau_on:
                    v.crystallized = True
                    v.z_phase = self.fold_z_phase(vec[2])
                    writes_this_tick += 1
                else:
                    self.total_zero_write_drops += 1
            else:
                if v.seem < tau_off:
                    v.crystallized = False
                else:
                    v.z_phase = self.fold_z_phase(vec[2])
                    writes_this_tick += 1

        # 3. Energy & closed-loop thermal update
        active_count = sum(1 for v in self.vertices.values() if v.crystallized)
        tick_energy = writes_this_tick * self.cfg.e_write + active_count * self.cfg.e_render
        self.total_writes += writes_this_tick
        self.total_energy_j += tick_energy

        self.temp += tick_energy * 1.5e4 - self.cfg.cooling_rate * (self.temp - self.cfg.t_ambient)
        if self.temp >= self.cfg.t_crit:
            self.lam = 1.0
        elif self.temp >= self.cfg.t_knee:
            ratio = (self.temp - self.cfg.t_knee) / (self.cfg.t_crit - self.cfg.t_knee)
            self.lam = min(1.0, max(self.lam, ratio))

        return {
            "lambda": round(self.lam, 3),
            "temp_c": round(self.temp, 3),
            "active_vertices": active_count,
            "writes": writes_this_tick,
            "zero_write_drops": self.total_zero_write_drops,
        }


if __name__ == "__main__":
    engine = VertpointEngine()
    for tick in range(10):
        obs = {
            "attended_cup": ((0.02, -0.01, 0.65), 0.30),
            "background_wall": ((0.40, 0.15, 4.20), 0.25),  # outside focal shell -> dropped
            "glanced_book": ((-0.10, 0.05, 1.10), 0.10 if tick < 3 else 0.0),
        }
        stats = engine.step(obs)
        print(f"Tick {tick:02d}: {stats}")
