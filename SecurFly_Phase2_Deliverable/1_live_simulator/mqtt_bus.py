"""
Thin wrapper around paho-mqtt for publishing live telemetry and listening
for attack-injection control commands.

Topic layout:
  uav/<id>/telemetry - published by the simulator, one JSON message per tick
  uav/control         - subscribed by the simulator; publish
                        {"uav_id": "UAV-2", "attack": "spoofing"} to inject,
                        or {"uav_id": "UAV-2", "attack": null} to clear
"""
import json
import paho.mqtt.client as mqtt


class MQTTBus:
    def __init__(self, broker="localhost", port=1883, on_control=None):
        self._on_control = on_control
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION1)
        self.client.on_message = self._handle_message
        self.client.on_connect = lambda c, u, f, rc, *a: c.subscribe("uav/control")
        self.client.connect(broker, port, keepalive=60)
        self.client.loop_start()

    def _handle_message(self, client, userdata, msg):
        if self._on_control is None:
            return
        try:
            payload = json.loads(msg.payload.decode())
            self._on_control(payload.get("uav_id"), payload.get("attack"))
        except Exception as exc:
            print(f"[mqtt_bus] bad control message: {exc}")

    def publish_telemetry(self, uav_id, report_dict):
        self.client.publish(f"uav/{uav_id}/telemetry", json.dumps(report_dict), qos=0)

    def close(self):
        self.client.loop_stop()
        self.client.disconnect()
