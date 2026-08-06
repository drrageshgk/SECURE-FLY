"""
Quick command-line trigger for injecting/clearing attacks on a running
swarm_simulator.py instance - this is what you press "live" during the
mentor demo.

Usage:
    python attack_cli.py UAV-2 spoofing
    python attack_cli.py UAV-2 dos
    python attack_cli.py UAV-2 clear
"""
import sys
import json
import paho.mqtt.publish as publish


def main():
    if len(sys.argv) != 3:
        print("usage: python attack_cli.py <uav_id> <spoofing|dos|jamming|clear>")
        sys.exit(1)

    uav_id, attack = sys.argv[1], sys.argv[2]
    attack_value = None if attack == "clear" else attack

    publish.single(
        "uav/control",
        payload=json.dumps({"uav_id": uav_id, "attack": attack_value}),
        hostname="localhost",
    )
    print(f"[attack_cli] {uav_id} -> {attack}")


if __name__ == "__main__":
    main()
