# RailCatenary Twin AI

**Public research prototype | Version 0.1.0**

A first reproducible computational module toward a physics-informed digital twin
of railway overhead contact systems and high-speed current collection. The
initial scope is deliberately narrow: idealized transverse wave propagation
and time-of-flight-based estimation of contact-wire tension.

## Scientific motivation

The project investigates how contact-wire mechanics, temperature-dependent
tension and pantograph motion affect the dynamic response of overhead
catenary systems. A long-term goal is to fuse noncontact measurements with a
physical model to support transparent research on current collection.

## Available now

- Analytical wave speed and train/wave speed ratio.
- Linear mass from material density and nominal cross-section.
- Time-of-flight inversion for tension with first-order uncertainty propagation.
- Reproducible CSV parameter sweep and self-tests; Python standard library only.

## Traction calculation

`traction_calc.py` computes a minimum-time run of one train from rest to rest:
speed profile, running time, energy at the pantograph and current. It accounts
for force and power limits, basic resistance, grades, curves (700/R), speed
limits over the full train length and braking curves.

```bash
python traction_calc.py --self-test
python traction_calc.py
python traction_calc.py --csv > traction_run.csv
```

The example train and route use invented round numbers, not data of a real
line. Supply voltage is constant; network voltage drop, coasting, regenerative
braking and interaction between trains are not modelled. Results have not been
compared with measurements or established traction software.

## Model

For a taut, uniform, flexible contact wire under small transverse displacements,
the ideal string equation is

    mu * d²y/dt² = T * d²y/dx²

so the transverse wave speed is c = sqrt(T/mu), where T is tensile force [N]
and mu is mass per unit length [kg/m]. The dimensionless speed ratio is
r = (v_kmh / 3.6) / c. It is an explanatory variable, not a current-collection
quality metric or a regulatory acceptance criterion.

For an identified wave travelling between two measurement positions separated
by distance d and arrival-time lag dt, c_hat = d/dt and T_hat = mu*c_hat².
The module propagates independent small standard uncertainties in d, dt and
mu by first-order linearization.

## Reproduce the examples

Requires Python 3.10 or newer; no additional dependencies.

```bash
python wave_model.py --self-test
python wave_model.py --tension-n 20000 --mass-kg-m 1.335 --speeds-kmh 100 160 200 250 300 350
python wave_model.py > example_sweep.csv
```

Example: an assumed tension of 20 kN and mass of 1.335 kg/m give a theoretical
speed of approximately 122.40 m/s (440.63 km/h); at 350 km/h the ratio is 0.7943.
All example parameters and data are illustrative, not measured values or
recommended settings for an operating line.

![Illustrative ratio of train speed to analytical wave speed](wave_speed_ratio.png)

The figure can be regenerated from the included CSV with `python plot_example.py`
(optional dependency: matplotlib).

```python
from wave_model import estimate_tension

result = estimate_tension(distance_m=20, lag_s=0.2, linear_mass_kg_m=1,
                          u_distance_m=0.02, u_lag_s=0.001,
                          u_mass_kg_m=0.01)
print(result)
```

## Limitations and validation status

This is a simplified analytical reference, not a validated digital twin or
a complete pantograph–catenary simulation. Real contact wires have bending
stiffness, damping, droppers, messenger-wire coupling, supports, reflections,
temperature effects and imperfections. Actual wave velocity may depend on
frequency and measurement setup. Reliable time-of-flight estimates require
synchronized sensors, identification of corresponding arrivals, calibration
and quantification of systematic errors. Contact-force statistics, loss
of contact and arcing are not predicted by this release. Do not use it to set
operational speeds, tensions or maintenance decisions.

Self-tests check analytic identities, uncertainty arithmetic and input
validation; independent experimental validation is planned.

## Research roadmap

1. **Measurement:** synchronized noncontact displacement signals, pulse arrival
   estimation, reflection rejection, uncertainty analysis.
2. **Dynamics:** finite-element or finite-difference contact/messenger wires,
   droppers, moving pantograph and unilateral contact.
3. **Data assimilation:** temperature, tension, LiDAR geometry, optical and
   vibration measurements; parameter estimation and anomaly detection.
4. **Verification:** mesh convergence, published benchmarks and authorized
   experimental measurements; quantify model error.
5. **Digital twin:** versioned data, reproducible workflows, visualization
   and clearly defined current-collection quality metrics.

No restricted infrastructure data are included.

## References

- U.S. Federal Railroad Administration, *Power Transfer to High Speed Vehicles*
  (1992), discussion of the tensioned-wire approximation and speed ratio:
  https://railroads.dot.gov/sites/fra.dot.gov/files/fra_net/16370/1992_POWER%20TRANSFER%20TO%20HIGH%20SPEED%20VEHICLES.PDF
- *Transient wave propagation analysis of a pantograph-catenary system*,
  Journal of Physics: Conference Series 744 (2016), 012086.
  https://doi.org/10.1088/1742-6596/744/1/012086
- *Wave propagation analysis in high-speed railway catenary system subjected to
  a moving pantograph*, Applied Mathematical Modelling.
  https://www.sciencedirect.com/science/article/pii/S0307904X18300131

## Contributing

Scientific review, test cases, documented benchmark data, and suggestions
for numerical verification are welcome. Clearly label simulated and measured
data and obtain permission before publishing any infrastructure records.
