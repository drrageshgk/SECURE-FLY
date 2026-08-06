"""
Generates a labelled telemetry dataset offline (no MQTT broker needed) by
running the same UAVAgent + AttackInjector used in the live simulator, but
driven by a fixed attack schedule instead of live CLI commands. This is
what feeds train_models.py.

Run:
    python generate_dataset.py --out dataset.csv --duration 300 --hz 5
"""
import argparse
import csv
import random

from uav_agent import UAVAgent
from attack_injector import AttackInjector

HOME_LAT, HOME_LON = 9.5916, 76.5222

CSV_FIELDS = [
    "uav_id", "timestamp", "battery_level", "signal_strength",
    "packet_loss_rate", "gps_deviation", "response_time",
    "spoofing_detected", "dos_detected", "latitude", "longitude",
    "altitude", "true_label",
]

# (uav_id, attack_type, start_frac, end_frac) - start/end as a fraction of total duration
DEFAULT_SCHEDULE = [
    ("UAV-2", "spoofing", 0.15, 0.30),
    ("UAV-3", "dos",      0.40, 0.55),
    ("UAV-4", "jamming",  0.65, 0.80),
    ("UAV-2", "dos",      0.85, 0.95),
]


def build_swarm(num_uavs, seed=42):
    random.seed(seed)
    agents = []
    for i in range(1, num_uavs + 1):
        agents.append(UAVAgent(
            uav_id=f"UAV-{i}",
            home_lat=HOME_LAT + random.uniform(-0.01, 0.01),
            home_lon=HOME_LON + random.uniform(-0.01, 0.01),
            radius_m=random.uniform(200, 400),
            speed_mps=random.uniform(8, 15),
        ))
    return agents


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="dataset.csv")
    parser.add_argument("--num-uavs", type=int, default=5)
    parser.add_argument("--hz", type=float, default=5.0)
    parser.add_argument("--duration", type=float, default=300.0, help="simulated seconds")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    agents = build_swarm(args.num_uavs, seed=args.seed)
    injector = AttackInjector()
    dt = 1.0 / args.hz
    n_steps = int(args.duration / dt)

    with open(args.out, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(CSV_FIELDS)

        for step in range(n_steps):
            t_frac = step / n_steps

            # Resolve, per UAV, whether ANY of its scheduled windows are active
            # right now - a UAV can appear more than once in DEFAULT_SCHEDULE
            # (different attacks at different times), so this must be computed
            # before calling set_attack(), not entry-by-entry.
            active_attack = {}
            for uav_id, attack, start, end in DEFAULT_SCHEDULE:
                if start <= t_frac < end:
                    active_attack[uav_id] = attack

            for agent in agents:
                injector.set_attack(agent.uav_id, active_attack.get(agent.uav_id))

                report = agent.sample_report(dt)
                report = injector.apply(report)
                d = report.to_dict()
                writer.writerow([d[k] for k in CSV_FIELDS])

    n_rows = n_steps * args.num_uavs
    print(f"[generate_dataset] wrote {n_rows} rows ({args.num_uavs} UAVs x {n_steps} steps) to {args.out}")
    print("[generate_dataset] attack schedule (fraction of run):")
    for entry in DEFAULT_SCHEDULE:
        print(f"    {entry[0]}: {entry[1]:>8} from {entry[2]*100:.0f}% to {entry[3]*100:.0f}%")


if __name__ == "__main__":
    main()
