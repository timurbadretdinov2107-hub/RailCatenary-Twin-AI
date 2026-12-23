"""Plot the illustrative analytical sweep; requires matplotlib."""
import csv
from pathlib import Path

import matplotlib.pyplot as plt

root = Path(__file__).resolve().parent
with (root / "example_sweep.csv").open(newline="") as f:
    data = list(csv.DictReader(f))
speed = [float(row["train_speed_kmh"]) for row in data]
ratio = [float(row["speed_ratio"]) for row in data]
c = float(data[0]["wave_speed_kmh"])
fig, ax = plt.subplots(figsize=(9, 5), layout="constrained")
ax.plot(speed, ratio, "o-", color="#176b87", lw=2.5, ms=6)
ax.set(xlabel="Train speed (km/h)", ylabel="Train / wave speed ratio, v/c",
       xlim=(90, 365), ylim=(0, 0.9))
ax.grid(alpha=0.22)
ax.set_title(f"Ideal contact-wire wave speed: {c:.1f} km/h",
             loc="left", fontsize=14, fontweight="bold")
ax.annotate(f"{ratio[-1]:.3f} at {speed[-1]:.0f} km/h", (speed[-1], ratio[-1]),
            xytext=(-8, 14), textcoords="offset points", ha="right",
            color="#176b87")
fig.suptitle("Illustrative analytical example | T = 20 kN, μ = 1.335 kg/m",
             fontsize=10, color="#4b5563")
fig.savefig(root / "wave_speed_ratio.png", dpi=180)
