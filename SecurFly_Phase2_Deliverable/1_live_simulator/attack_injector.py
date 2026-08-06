"""
Injects realistic anomaly patterns into a UAV's telemetry, on command.

Attack profiles are derived from the same metrics TrustManager.sol already
scores against (Section 4.4.3 of the Phase 1 report):
  - spoofing -> high gps_deviation, spoofing_detected flag
  - dos      -> high packet_loss_rate + response_time, dos_detected flag
  - jamming  -> collapsed signal_strength + moderate packet loss (no
               dedicated on-chain flag - useful for testing whether the
               anomaly model catches attacks TrustManager doesn't score yet)
"""
import random
from telemetry import BehaviorReport

ATTACK_TYPES = ("spoofing", "dos", "jamming")


class AttackInjector:
    def __init__(self):
        self._active = {}   # uav_id -> attack_type

    def set_attack(self, uav_id, attack_type):
        if attack_type in (None, "", "clear"):
            self._active.pop(uav_id, None)
        elif attack_type in ATTACK_TYPES:
            self._active[uav_id] = attack_type
        else:
            print(f"[attack_injector] ignoring unknown attack type: {attack_type}")

    def clear_all(self):
        self._active.clear()

    def apply(self, report: BehaviorReport) -> BehaviorReport:
        attack = self._active.get(report.uav_id)
        if attack == "spoofing":
            report.gps_deviation = random.randint(65, 100)
            report.spoofing_detected = True
            report.true_label = "SPOOFING"
        elif attack == "dos":
            report.packet_loss_rate = random.randint(70, 100)
            report.response_time = random.randint(700, 2000)
            report.dos_detected = True
            report.true_label = "DOS"
        elif attack == "jamming":
            report.signal_strength = random.randint(0, 20)
            report.packet_loss_rate = random.randint(40, 85)
            report.true_label = "JAMMING"
        return report
