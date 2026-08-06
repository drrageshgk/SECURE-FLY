"""
Orchestrates N simulated UAVs: ticks each one, applies any active attack,
publishes live telemetry over MQTT, and optionally records a labelled CSV
dataset for offline model training.

Run:
    python swarm_simulator.py --num-uavs 5 --hz 2
    python swarm_simulator.py --num-uavs 5 --hz 5 --record dataset.csv --duration 120
"""
import argparse
import csv
import random
import time

from uav_agent import UAVAgent
from attack_injector import AttackInjector
from mqtt_bus import MQTTBus

HOME_LAT, HOME_LON = 9.5916, 76.5222  # IIIT Kottayam, used as a demo anchor point

CSV_FIELDS = [
    "uav_id", "timestamp", "battery_level", "signal_strength",
    "packet_loss_rate", "gps_deviation", "response_time",
    "spoofing_detected", "dos_detected", "latitude", "longitude",
    "altitude", "true_label",
]


def build_swarm(num_uavs):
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
    parser.add_argument("--num-uavs", type=int, default=5)
    parser.add_argument("--hz", type=float, default=2.0, help="telemetry rate per UAV")
    parser.add_argument("--broker", default="localhost")
    parser.add_argument("--port", type=int, default=1883)
    parser.add_argument("--record", default=None, help="optional CSV path to log a labelled dataset")
    parser.add_argument("--duration", type=float, default=0.0, help="seconds to run, 0 = forever")
    args = parser.parse_args()

    injector = AttackInjector()
    bus = MQTTBus(args.broker, args.port, on_control=injector.set_attack)
    agents = build_swarm(args.num_uavs)

    csv_writer = csv_file = None
    if args.record:
        csv_file = open(args.record, "w", newline="")
        csv_writer = csv.writer(csv_file)
        csv_writer.writerow(CSV_FIELDS)

    dt = 1.0 / args.hz
    start = time.time()
    print(f"[swarm_simulator] {args.num_uavs} UAVs streaming to "
          f"{args.broker}:{args.port} at {args.hz} Hz (Ctrl+C to stop)")

    try:
        while True:
            for agent in agents:
                report = agent.sample_report(dt)
                report = injector.apply(report)
                d = report.to_dict()
                bus.publish_telemetry(agent.uav_id, d)
                if csv_writer:
                    csv_writer.writerow([d[k] for k in CSV_FIELDS])
            if csv_file:
                csv_file.flush()
            if args.duration and (time.time() - start) > args.duration:
                break
            time.sleep(dt)
    except KeyboardInterrupt:
        print("\n[swarm_simulator] stopped")
    finally:
        bus.close()
        if csv_file:
            csv_file.close()


if __name__ == "__main__":
    main()
