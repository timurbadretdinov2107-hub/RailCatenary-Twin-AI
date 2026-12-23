"""Single-train traction calculation: speed, running time, energy, current.

Research prototype; not validated for operational railway decisions.
No third-party Python packages are required. SI units unless a name says otherwise.
"""
from __future__ import annotations

import argparse
import csv
import math
import sys
from dataclasses import dataclass, field

from wave_model import nonnegative, positive

G = 9.80665  # m/s^2


@dataclass(frozen=True)
class Train:
    mass_t: float
    length_m: float
    max_force_kn: float
    max_power_kw: float  # mechanical power at the wheel rim
    # Specific basic resistance, N/kN: a + b*v + c*v^2, v in km/h.
    res_a: float
    res_b: float
    res_c: float
    rotating_mass: float = 0.06
    braking_m_s2: float = 0.5
    efficiency: float = 0.85  # pantograph to wheel rim
    auxiliary_kw: float = 0.0

    def __post_init__(self) -> None:
        for name in ("mass_t", "max_force_kn", "max_power_kw", "braking_m_s2",
                     "efficiency"):
            positive(name, getattr(self, name))
        for name in ("length_m", "res_a", "res_b", "res_c", "rotating_mass",
                     "auxiliary_kw"):
            nonnegative(name, getattr(self, name))
        if self.efficiency > 1:
            raise ValueError("efficiency must not exceed 1")

    @property
    def inertia_kg(self) -> float:
        return self.mass_t * 1000 * (1 + self.rotating_mass)

    def available_force_n(self, v: float) -> float:
        limit = self.max_force_kn * 1000
        return limit if v <= 0 else min(limit, self.max_power_kw * 1000 / v)

    def basic_resistance_n(self, v: float) -> float:
        kmh = v * 3.6
        return self.mass_t * G * (self.res_a + self.res_b * kmh
                                  + self.res_c * kmh * kmh)


@dataclass(frozen=True)
class Section:
    length_m: float
    grade_permille: float = 0.0  # positive uphill
    limit_kmh: float = 100.0
    radius_m: float = math.inf  # infinity = straight track

    def __post_init__(self) -> None:
        positive("section length", self.length_m)
        positive("speed limit", self.limit_kmh)
        if not math.isfinite(self.grade_permille):
            raise ValueError("grade must be finite")
        if math.isnan(self.radius_m) or self.radius_m <= 0:
            raise ValueError("radius must be positive")

    @property
    def equivalent_grade(self) -> float:
        """Grade plus the empirical curve resistance 700/R, both in N/kN."""
        return self.grade_permille + 700 / self.radius_m


@dataclass(frozen=True)
class Point:
    """State at the end of a step; force and power are averages over the step."""
    position_m: float
    time_s: float
    speed_kmh: float
    force_kn: float  # positive traction, negative braking
    power_kw: float  # at the pantograph; braking energy is not returned
    current_a: float


@dataclass
class Result:
    points: list[Point] = field(default_factory=list)
    traction_work_j: float = 0.0
    braking_work_j: float = 0.0
    resistance_work_j: float = 0.0
    energy_j: float = 0.0

    @property
    def time_s(self) -> float:
        return self.points[-1].time_s

    @property
    def energy_kwh(self) -> float:
        return self.energy_j / 3.6e6

    @property
    def max_current_a(self) -> float:
        return max(p.current_a for p in self.points)

    @property
    def rms_current_a(self) -> float:
        total = previous = 0.0
        for p in self.points:
            total += p.current_a ** 2 * (p.time_s - previous)
            previous = p.time_s
        return math.sqrt(total / self.time_s)


def simulate(train: Train, route: list[Section], step_m: float = 10.0,
             voltage_kv: float = 27.5, power_factor: float = 1.0) -> Result:
    """Minimum-time run from rest to rest within all limits.

    Position is that of the train head. A speed limit applies until the tail
    leaves the section. Grade and curve resistance are averaged over the train
    length; the first section is extended backwards beneath a starting train.
    Voltage is constant: the traction network voltage drop is not modelled.
    """
    positive("step", step_m)
    positive("voltage", voltage_kv)
    positive("power factor", power_factor)
    if power_factor > 1:
        raise ValueError("power factor must not exceed 1")
    if not route:
        raise ValueError("route must contain at least one section")

    ends = []
    total = 0.0
    for section in route:
        total += section.length_m
        ends.append(total)
    n = max(2, math.ceil(total / step_m))
    ds = total / n

    def grade_integral(x: float) -> float:
        if x <= 0:
            return x * route[0].equivalent_grade
        value = start = 0.0
        for section, end in zip(route, ends):
            value += (min(x, end) - start) * section.equivalent_grade
            if x <= end:
                break
            start = end
        return value

    def mean_grade(x: float) -> float:
        span = max(train.length_m, ds)
        return (grade_integral(x) - grade_integral(x - span)) / span

    def limit_m_s(tail: float, head: float) -> float:
        start = 0.0
        limits = []
        for section, end in zip(route, ends):
            if end > tail and start < head:
                limits.append(section.limit_kmh)
            start = end
        return min(limits) / 3.6

    cells = [limit_m_s(i * ds - train.length_m, (i + 1) * ds) for i in range(n)]
    envelope = [0.0] + [min(cells[i - 1], cells[i]) for i in range(1, n)] + [0.0]
    for i in range(n - 1, 0, -1):  # braking curves, from the end backwards
        reachable = math.sqrt(envelope[i + 1] ** 2 + 2 * train.braking_m_s2 * ds)
        envelope[i] = min(envelope[i], reachable)

    result = Result()
    weight_kn = train.mass_t * G
    v = t = 0.0
    for i in range(n):
        slope_n = weight_kn * mean_grade((i + 0.5) * ds)
        v_mean = v
        for _ in range(4):  # fixed-point iteration for the step-average speed
            force = train.available_force_n(v_mean)
            resistance = train.basic_resistance_n(v_mean) + slope_n
            square = v * v + 2 * ds * (force - resistance) / train.inertia_kg
            v_next = min(math.sqrt(max(square, 0.0)), envelope[i + 1])
            v_mean = (v + v_next) / 2
        if v_mean <= 0 or (v_next <= 0 and i < n - 1):
            raise ValueError(f"train stalls near {i * ds:.0f} m: "
                             "traction is insufficient for the grade")
        resistance = train.basic_resistance_n(v_mean) + slope_n
        acceleration = (v_next ** 2 - v ** 2) / (2 * ds)
        force = train.inertia_kg * acceleration + resistance
        dt = ds / v_mean
        t += dt
        traction = max(force, 0.0)
        power = traction * v_mean / train.efficiency + train.auxiliary_kw * 1000
        result.traction_work_j += traction * ds
        result.braking_work_j += max(-force, 0.0) * ds
        result.resistance_work_j += resistance * ds
        result.energy_j += power * dt
        v = v_next
        result.points.append(Point((i + 1) * ds, t, v * 3.6, force / 1000,
                                   power / 1000,
                                   power / (voltage_kv * 1000 * power_factor)))
    return result


# Invented round numbers for demonstration, not data of a real train or line.
EXAMPLE_TRAIN = Train(mass_t=450, length_m=200, max_force_kn=250,
                      max_power_kw=6000, res_a=1.2, res_b=0.01, res_c=0.00015,
                      auxiliary_kw=300)
EXAMPLE_ROUTE = [Section(2000, 0, 80), Section(8000, 4, 160),
                 Section(5000, 9, 160, 2000), Section(5000, -6, 160),
                 Section(3000, 0, 100, 800), Section(7000, 2, 160)]


def self_test() -> None:
    # Constant force without resistance: s = a*t^2/2 up to the midpoint,
    # then symmetric braking at the same 0.5 m/s^2.
    ideal = Train(100, 0, 50, 1e9, 0, 0, 0, rotating_mass=0, efficiency=1)
    run = simulate(ideal, [Section(2000, 0, 1000)], 1)
    assert math.isclose(run.time_s, 2 * math.sqrt(2 * 1000 / .5), rel_tol=2e-3)
    assert math.isclose(run.energy_j, 50_000 * 1000, rel_tol=2e-3)

    # Constant power: steady speed where P/v equals resistance, m*g*a.
    slow = Train(1000, 0, 500, 980.665, 5, 0, 0, efficiency=1)
    run = simulate(slow, [Section(60_000, 0, 200)], 20)
    assert math.isclose(max(p.speed_kmh for p in run.points), 72, rel_tol=2e-3)

    # A long train keeps the lower limit until its tail has cleared it.
    run = simulate(EXAMPLE_TRAIN, [Section(3000, 0, 60), Section(5000, 0, 120)])
    assert all(p.speed_kmh <= 60 + 1e-9 for p in run.points if p.position_m <= 3200)
    assert max(p.speed_kmh for p in run.points) > 100

    # Curve resistance is equivalent to a grade of 700/R.
    curve = simulate(EXAMPLE_TRAIN, [Section(5000, 0, 100, 700)])
    grade = simulate(EXAMPLE_TRAIN, [Section(5000, 1, 100)])
    assert math.isclose(curve.energy_j, grade.energy_j)

    # Example: work balance from rest to rest, force and power limits, step size.
    run = simulate(EXAMPLE_TRAIN, EXAMPLE_ROUTE)
    assert math.isclose(run.traction_work_j,
                        run.resistance_work_j + run.braking_work_j, rel_tol=1e-9)
    assert max(p.force_kn for p in run.points) <= 250 * 1.001
    assert max(p.power_kw for p in run.points) <= (6000 / .85 + 300) * 1.001
    fine = simulate(EXAMPLE_TRAIN, EXAMPLE_ROUTE, 2.5)
    assert math.isclose(run.time_s, fine.time_s, rel_tol=5e-3)
    assert math.isclose(run.energy_j, fine.energy_j, rel_tol=5e-3)

    for bad in (lambda: simulate(EXAMPLE_TRAIN, [Section(5000, 80, 100)]),
                lambda: simulate(EXAMPLE_TRAIN, []),
                lambda: Section(100, 0, 0),
                lambda: Section(100, 0, 100, -1)):
        try:
            bad()
        except ValueError:
            pass
        else:
            raise AssertionError("invalid input accepted")
    print("All traction calculation tests passed.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--step-m", type=float, default=10)
    parser.add_argument("--voltage-kv", type=float, default=27.5)
    parser.add_argument("--power-factor", type=float, default=1.0)
    parser.add_argument("--csv", action="store_true", help="print every step")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return
    try:
        run = simulate(EXAMPLE_TRAIN, EXAMPLE_ROUTE, args.step_m,
                       args.voltage_kv, args.power_factor)
    except ValueError as exc:
        parser.error(str(exc))
    if args.csv:
        out = csv.writer(sys.stdout, lineterminator="\n")
        out.writerow(["position_m", "time_s", "speed_kmh", "force_kn",
                      "power_kw", "current_a"])
        for p in run.points:
            out.writerow([f"{p.position_m:.1f}", f"{p.time_s:.2f}",
                          f"{p.speed_kmh:.2f}", f"{p.force_kn:.2f}",
                          f"{p.power_kw:.1f}", f"{p.current_a:.2f}"])
        return
    print(f"Running time:    {run.time_s / 60:.2f} min")
    print(f"Maximum speed:   {max(p.speed_kmh for p in run.points):.1f} km/h")
    print(f"Energy:          {run.energy_kwh:.1f} kWh")
    print(f"Maximum current: {run.max_current_a:.1f} A")
    print(f"RMS current:     {run.rms_current_a:.1f} A")


if __name__ == "__main__":
    main()
