# Phase 2 - Tool & Design Choice Justification

This mirrors the "Design Choices and Justification" structure from the
Phase 1 report, applied to the four new Phase 2 components.

## 1. UAV swarm simulator

| Option | Why considered | Why decided against / for |
|---|---|---|
| Microsoft AirSim | Photorealistic, industry-known name | Discontinued by Microsoft in 2022; maintained forks (Cosys-AirSim) require Unreal Engine 5 + GPU, disproportionate for a cybersecurity-focused project |
| gym-pybullet-drones / PyFlyt | Real multi-drone physics, pure Python, actively maintained | Good future upgrade, deferred this sprint to keep the critical path (streaming + attacks + models + blockchain) working end-to-end first |
| **Custom kinematic simulator (chosen)** | Zero heavy dependencies, telemetry schema can be built to match `TrustManager.sol`'s `BehaviorReport` struct exactly | Trade-off: circular patrol motion, not true flight dynamics - acceptable because the security-relevant signal is in the behavioural metrics, not the flight path realism |

## 2. Streaming transport: MQTT (`paho-mqtt` + Mosquitto)

Chosen because real UAV ground-control systems commonly bridge MAVLink
telemetry onto MQTT for exactly this kind of pub/sub distribution to
multiple consumers (models, dashboards, loggers) - this isn't an arbitrary
substitute for a database, it mirrors how a real telemetry link would be
architected. Verified live: see `5_proof_and_docs/live_stream_normal.log`
and `live_stream_after_spoofing_injected.log` - the same UAV's
`gps_deviation` jumps from single digits to 65-100 and `true_label`
flips the instant an attack is injected over the `uav/control` topic,
while sibling UAVs stay unaffected.

## 3. Anomaly detection models: Isolation Forest vs Autoencoder

Both trained **only** on the five continuous behavioural metrics
(`battery_level`, `signal_strength`, `packet_loss_rate`, `gps_deviation`,
`response_time`) - not on the `spoofing_detected`/`dos_detected` flags,
since in the real system producing those flags is the model's job, not
an input to it.

| Model | Precision | Recall | F1 | ROC-AUC | Spoofing recall | DoS recall | Jamming recall |
|---|---|---|---|---|---|---|---|
| Isolation Forest | 0.661 | 0.522 | 0.583 | 0.842 | 0.187 | 0.700 | 0.560 |
| Autoencoder (MLP bottleneck) | 0.899 | 1.000 | 0.947 | 1.000 | 1.000 | 1.000 | 1.000 |

(Full numbers, confusion matrices: `2_dataset_and_models/models/metrics_report.md`)

**Reading these honestly, not just favourably:** Isolation Forest is
noticeably weaker at spoofing specifically (only 18.7% recall) - spoofing's
signature (elevated GPS deviation with everything else normal) doesn't
isolate as cleanly in a tree-partition sense as DoS/jamming's multi-metric
degradation does. The autoencoder's near-perfect score is a genuine result,
but also a signal that these synthetic attacks are still fairly separable
from normal telemetry ranges - the honest next step, not hidden here, is to
narrow the attack/normal gap in the simulator and re-run this evaluation
before treating 100% as representative of the real problem.

**Autoencoder implementation note:** built as a bottleneck `MLPRegressor`
(scikit-learn), not the LSTM-Autoencoder proposed in the Phase 1 report.
This is a deliberate scope decision - it needed no GPU/heavy PyTorch
install, trained in seconds on this dataset, and is a fair proxy for a
dense (non-temporal) autoencoder. The LSTM variant, which captures
*sequential* drift across a time window rather than scoring each instant
independently, is the natural next iteration once the pipeline buffers
telemetry into fixed-length windows per UAV.

## 4. Federated learning framework: Flower (`flwr`)

Actively maintained (v1.32.1 as of July 2026), Oxford-research origin,
framework-agnostic with first-class PyTorch support, and its simulation
engine (`start_simulation`) lets multiple virtual FL clients run on one
machine - exactly what's needed to demo N simulated UAVs without N
physical machines.

**Important honesty point for the mentor conversation:** Flower's native
mode is server-orchestrated FedAvg, which is *not* the same as the
gossip-style P2P aggregation the Phase 1 report committed to. Planned
approach: use Flower's simulation as a **centralized baseline**, and build
the actual gossip layer with `pyzmq` (lightweight peer sockets) as the
real contribution - then run both and compare convergence speed and, more
importantly, resilience (kill one "ground station" mid-round and see
which one keeps learning). Not yet implemented in this 15% slice; flagged
here as the next milestone rather than silently substituting one for the
other.

## 5. Blockchain bridge: `web3.py`

Python-side equivalent of the `ethers.js` already used in Phase 1's JS
deployment/test scripts. Verified live end-to-end against a real deployed
contract (not mocked): `5_proof_and_docs/blockchain_bridge_live_run.log`
shows an actual on-chain `reportBehavior()` transaction hash, and the
trust score reading 100 before and 60 after a spoofing report - a live
state change, not a hardcoded value. `contracts/TrustManagerLite.sol`
implements the identical tiered scoring logic as `TrustManager.sol`
Section 4.4.3 (spoofing -40, DoS -35, warning -10/-20, normal +2 capped
at 100) so this bridge script works unmodified against the real
Phase 1 contract once pointed at its deployed address and ABI.

## 6. Dashboard: Streamlit

Chosen over a custom React/WebSocket build for development speed - it's
Python-native (matches the rest of the stack), and its polling-based
rerender model is sufficient for the ~1-2Hz telemetry rate used here.
Verified to boot and serve (`HTTP 200`) while the simulator streams live
data and the MQTT control channel is wired up for one-click attack
injection from the UI. A custom WebSocket+Chart.js frontend remains a
worthwhile visual upgrade for the final Phase 2 presentation if time
allows, noted as a stretch goal rather than blocking this sprint.
