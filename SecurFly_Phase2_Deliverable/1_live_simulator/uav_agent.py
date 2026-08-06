"""
Lightweight kinematic model for a single simulated UAV.

Deliberately NOT a full flight-dynamics engine (no AirSim/PyBullet
dependency) so it runs anywhere with just the standard library. Each UAV
flies a looping patrol route around a home point and reports realistic
behavioural metrics every tick.

Upgrade path: replace step_position() with a PyFlyt / gym-pybullet-drones
call if you later want true physics - the telemetry schema stays identical,
so nothing downstream (MQTT, models, blockchain bridge) has to change.
"""
import math
import random
import time

from telemetry import BehaviorReport


class UAVAgent:
    def __init__(self, uav_id: str, home_lat: float, home_lon: float,
                 radius_m: float = 300.0, speed_mps: float = 12.0):
        self.uav_id = uav_id
        self.home_lat = home_lat
        self.home_lon = home_lon
        self.radius_m = radius_m
        self.speed_mps = speed_mps
        self.altitude = random.uniform(80, 120)
        self._angle = random.uniform(0, 2 * math.pi)
        self._angular_speed = speed_mps / max(radius_m, 1.0)
        self.battery = 100.0

    def step_position(self, dt: float):
        """Advance the UAV along a circular patrol route around its home point."""
        self._angle += self._angular_speed * dt
        # crude meters-to-degrees conversion, fine for a local demo area
        dlat = (self.radius_m * math.sin(self._angle)) / 111_111
        dlon = (self.radius_m * math.cos(self._angle)) / (
            111_111 * math.cos(math.radians(self.home_lat))
        )
        return self.home_lat + dlat, self.home_lon + dlon, self.altitude

    def sample_report(self, dt: float) -> BehaviorReport:
        """Generate one BehaviorReport reflecting normal flight conditions."""
        lat, lon, alt = self.step_position(dt)
        self.battery = max(0.0, self.battery - dt * 0.02)  # slow drain

        return BehaviorReport(
            uav_id=self.uav_id,
            battery_level=int(self.battery),
            signal_strength=random.randint(80, 98),
            packet_loss_rate=random.randint(0, 5),
            gps_deviation=random.randint(0, 8),
            response_time=random.randint(30, 90),
            spoofing_detected=False,
            dos_detected=False,
            latitude=lat,
            longitude=lon,
            altitude=alt,
            true_label="NORMAL",
        )
