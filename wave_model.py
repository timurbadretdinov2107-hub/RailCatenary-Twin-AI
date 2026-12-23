"""Analytical baseline for contact-wire transverse waves (SI units).

Research prototype; not validated for operational railway decisions.
No third-party Python packages are required.
"""
from __future__ import annotations

import argparse
import csv
import math
import sys
from dataclasses import dataclass


def positive(name: str, value: float) -> float:
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be finite and positive")
    return value


def nonnegative(name: str, value: float) -> float:
    if not math.isfinite(value) or value < 0:
        raise ValueError(f"{name} must be finite and nonnegative")
    return value


@dataclass(frozen=True)
class ContactWire:
    tension_n: float
    linear_mass_kg_m: float

    def __post_init__(self) -> None:
        positive("tension", self.tension_n)
        positive("linear mass", self.linear_mass_kg_m)

    @classmethod
    def from_material(cls, tension_n: float, area_mm2: float,
                      density_kg_m3: float) -> ContactWire:
        area_m2 = positive("area", area_mm2) * 1e-6
        return cls(tension_n, area_m2 * positive("density", density_kg_m3))

    @property
    def speed_m_s(self) -> float:
        return math.sqrt(self.tension_n / self.linear_mass_kg_m)

    def passage_time_s(self, distance_m: float) -> float:
        return positive("distance", distance_m) / self.speed_m_s

    def speed_ratio(self, train_kmh: float) -> float:
        return nonnegative("train speed", train_kmh) / 3.6 / self.speed_m_s


@dataclass(frozen=True)
class TimeOfFlightEstimate:
    wave_speed_m_s: float
    tension_n: float
    standard_uncertainty_speed_m_s: float
    standard_uncertainty_tension_n: float


def estimate_tension(distance_m: float, lag_s: float, linear_mass_kg_m: float,
                     u_distance_m: float = 0.0, u_lag_s: float = 0.0,
                     u_mass_kg_m: float = 0.0) -> TimeOfFlightEstimate:
    """Estimate ideal string tension using an independently tracked wave arrival.

    Uncertainties are first-order standard uncertainties; inputs assumed independent.
    Reflections, dispersion, clock offset and other systematic biases are not included.
    """
    d = positive("distance", distance_m)
    dt = positive("lag", lag_s)
    mu = positive("linear mass", linear_mass_kg_m)
    ud = nonnegative("distance uncertainty", u_distance_m)
    ut = nonnegative("lag uncertainty", u_lag_s)
    um = nonnegative("mass uncertainty", u_mass_kg_m)
    c = d / dt
    tension = mu * c * c
    rel_c = math.hypot(ud / d, ut / dt)
    rel_t = math.hypot(um / mu, 2 * rel_c)
    return TimeOfFlightEstimate(c, tension, c * rel_c, tension * rel_t)


def self_test() -> None:
    # Exact analytic reference: 10 kN / 1 kg/m => 100 m/s.
    wire = ContactWire(10_000, 1)
    assert math.isclose(wire.speed_m_s, 100)
    assert math.isclose(wire.speed_ratio(360), 1)
    assert math.isclose(wire.passage_time_s(20), .2)
    copper_example = ContactWire.from_material(20_000, 150, 8900)
    assert math.isclose(copper_example.linear_mass_kg_m, 1.335)
    estimate = estimate_tension(20, .2, 1)
    assert math.isclose(estimate.wave_speed_m_s, 100)
    assert math.isclose(estimate.tension_n, 10_000)
    uncertain = estimate_tension(20, .2, 1, .02, .001, .01)
    assert math.isclose(uncertain.standard_uncertainty_tension_n,
                        10_000 * math.sqrt(.01**2 + 4 * (.001**2 + .005**2)))
    for invalid in (0, -1, math.nan, math.inf):
        try:
            ContactWire(invalid, 1)
        except ValueError:
            pass
        else:
            raise AssertionError("invalid input accepted")
    print("All analytical and input-validation tests passed.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tension-n", type=float, default=20_000)
    parser.add_argument("--mass-kg-m", type=float, default=1.335)
    parser.add_argument("--speeds-kmh", type=float, nargs="+",
                        default=[100, 160, 200, 250, 300, 350])
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return
    try:
        wire = ContactWire(args.tension_n, args.mass_kg_m)
        ratios = [(v, wire.speed_ratio(v)) for v in args.speeds_kmh]
    except ValueError as exc:
        parser.error(str(exc))
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow(["train_speed_kmh", "tension_n", "linear_mass_kg_m",
                  "wave_speed_m_s", "wave_speed_kmh", "speed_ratio"])
    for v, ratio in ratios:
        out.writerow([v, wire.tension_n, wire.linear_mass_kg_m,
                      f"{wire.speed_m_s:.6f}", f"{3.6 * wire.speed_m_s:.6f}",
                      f"{ratio:.6f}"])


if __name__ == "__main__":
    main()
