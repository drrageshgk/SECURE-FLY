"""
BehaviorReport schema - mirrors the Solidity struct in TrustManager.sol
field-for-field, so this data can be sent straight into reportBehavior()
via web3.py later with zero remapping.
"""
from dataclasses import dataclass, asdict, field
import time


@dataclass
class BehaviorReport:
    uav_id: str
    timestamp: float = field(default_factory=time.time)

    # --- Fields that map 1:1 onto TrustManager.sol's BehaviorReport struct ---
    battery_level: int = 100        # 0-100 (%)
    signal_strength: int = 100      # 0-100 (RSSI-like index)
    packet_loss_rate: int = 0       # 0-100 (%)
    gps_deviation: int = 0          # 0-100 (position error metric)
    response_time: int = 50         # ms, command round-trip latency
    spoofing_detected: bool = False
    dos_detected: bool = False

    # --- Extra fields for the live map / dashboard, not sent on-chain ---
    latitude: float = 0.0
    longitude: float = 0.0
    altitude: float = 0.0

    # --- Ground-truth label, only used for offline dataset export/training ---
    true_label: str = "NORMAL"      # NORMAL | SPOOFING | DOS | JAMMING

    def to_dict(self):
        return asdict(self)
