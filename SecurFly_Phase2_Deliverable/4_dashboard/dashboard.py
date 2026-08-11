"""
Live swarm dashboard - subscribes to the same uav/+/telemetry MQTT stream
swarm_simulator.py publishes to, and polls uav/control to trigger attacks
straight from the UI.

Fix vs. the first version: the auto-refreshing section now lives inside a
single @st.fragment(run_every=...) instead of the whole script looping on
time.sleep()+st.rerun(). The old pattern re-executes the ENTIRE script on a
timer, and because the page's element tree changes shape (an "empty" state
vs. a "populated" state), Streamlit's frontend can occasionally fail to
fully replace the previous run's DOM before the next one lands - which is
exactly the "two renders stacked on top of each other" symptom (an empty
"waiting for telemetry" banner sitting above populated UAV expanders).
st.fragment() re-renders only its own contained block in place, which is
the supported way to do this and doesn't have that failure mode.

Run (with swarm_simulator.py already running against a broker):
    streamlit run dashboard.py
"""
import json
import threading

import pandas as pd
import paho.mqtt.client as mqtt
import paho.mqtt.publish as publish
import streamlit as st

MAX_POINTS = 200
BROKER, PORT = "localhost", 1883

_lock = threading.Lock()
_telemetry_store = {}  # uav_id -> list[dict] - module-level, NOT session_state,
                        # because the MQTT callback runs on paho's own thread


def _on_message(client, userdata, msg):
    try:
        payload = json.loads(msg.payload.decode())
        uav_id = payload["uav_id"]
        with _lock:
            buf = _telemetry_store.setdefault(uav_id, [])
            buf.append(payload)
            if len(buf) > MAX_POINTS:
                del buf[0]
    except Exception:
        pass


def get_mqtt_client():
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION1)
    client.on_message = _on_message
    client.connect(BROKER, PORT, keepalive=60)
    client.subscribe("uav/+/telemetry")
    client.loop_start()
    return client


st.set_page_config(page_title="SecurFly - Live Swarm Dashboard", layout="wide")

if "mqtt_started" not in st.session_state:
    st.session_state.mqtt_client = get_mqtt_client()
    st.session_state.mqtt_started = True

st.title("SecurFly - Live Swarm Telemetry")
st.caption(
    "Subscribed to uav/+/telemetry over MQTT - this is a live stream from "
    "swarm_simulator.py, not a static dataset. Auto-refreshes every second."
)


@st.fragment(run_every="1s")
def live_section():
    with _lock:
        snapshot = {uav: list(rows) for uav, rows in _telemetry_store.items()}

    if not snapshot:
        st.info(
            "Waiting for telemetry... start `python swarm_simulator.py` "
            "against this broker to begin streaming."
        )
        uav_options = ["UAV-1", "UAV-2", "UAV-3"]
    else:
        col_left, col_right = st.columns([2, 1])

        map_rows = [
            {"lat": rows[-1]["latitude"], "lon": rows[-1]["longitude"]}
            for rows in snapshot.values() if rows
        ]
        if map_rows:
            col_left.subheader("Live swarm map")
            col_left.map(pd.DataFrame(map_rows))

        col_right.subheader("Status")
        for uav_id, rows in sorted(snapshot.items()):
            last = rows[-1]
            attacked = last.get("spoofing_detected") or last.get("dos_detected")
            status = "\U0001F534 ATTACK" if attacked else "\U0001F7E2 normal"
            col_right.write(f"**{uav_id}** -- {status} -- label={last.get('true_label')}")

        st.subheader("Per-UAV telemetry (last N samples)")
        for uav_id, rows in sorted(snapshot.items()):
            df = pd.DataFrame(rows)
            with st.expander(f"{uav_id} ({len(df)} samples buffered)"):
                st.line_chart(
                    df.set_index("timestamp")[["gps_deviation", "packet_loss_rate", "signal_strength"]]
                )
        uav_options = sorted(snapshot.keys())

    st.divider()
    st.subheader("Inject an attack (live)")
    c1, c2, c3 = st.columns(3)
    target_uav = c1.selectbox("UAV", uav_options, key="target_uav")
    attack_type = c2.selectbox("Attack", ["spoofing", "dos", "jamming", "clear"], key="attack_type")
    if c3.button("Inject", use_container_width=True, key="inject_btn"):
        publish.single(
            "uav/control",
            payload=json.dumps({
                "uav_id": target_uav,
                "attack": None if attack_type == "clear" else attack_type,
            }),
            hostname=BROKER,
        )
        st.success(f"Sent: {target_uav} -> {attack_type}")


live_section()