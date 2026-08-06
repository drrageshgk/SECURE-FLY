# SecurFly Phase 2 - First Implementation Slice (~15%)

This package is a working, tested slice of Phase 2: a **live** telemetry
pipeline (not static CSVs pretending to be live), two trained and honestly
evaluated anomaly-detection baselines, and a **real** on-chain trust-score
update triggered from Python - the exact loop your Phase 1 report promised
but hadn't wired end-to-end yet.

Every claim below was actually run in a sandbox before being included here
- see `5_proof_and_docs/` for raw logs (transaction hashes, live telemetry
before/after an attack injection, model metrics) rather than descriptions.

## What's in each folder

| Folder | What it is | Proof it works |
|---|---|---|
| `1_live_simulator/` | N simulated UAVs streaming telemetry over MQTT, with live attack injection (spoofing/DoS/jamming) via a control topic | `5_proof_and_docs/live_stream_*.log` |
| `2_dataset_and_models/` | Labelled dataset generator + Isolation Forest & Autoencoder baselines, trained and evaluated | `metrics_report.md`, `metrics.json` |
| `3_blockchain_bridge/` | Trimmed contract matching `TrustManager.sol`'s scoring logic + a `web3.py` script that calls `reportBehavior()` on a real deployed instance | `5_proof_and_docs/blockchain_*.log` |
| `4_dashboard/` | Streamlit live dashboard subscribing to the same MQTT stream, with an attack-injection button | Boot-tested (HTTP 200) while simulator streamed live |
| `5_proof_and_docs/` | Raw run logs + `Tool_Justification.md` (why each tool/model was chosen, with the actual numbers) | -- |

## How this maps to the 15% checklist

1. **Streaming simulator, schema matching `BehaviorReport`, 3 attack modes** -> `1_live_simulator/` (done, live-tested)
2. **Baseline models with a real metrics table** -> `2_dataset_and_models/models/metrics_report.md` (done)
3. **web3.py bridge, live trust-score change on-chain** -> `3_blockchain_bridge/` (done, live-tested: 100 -> 60 on a real transaction)
4. **Tool justification doc** -> `5_proof_and_docs/Tool_Justification.md` (done)
5. **Minimal live dashboard** -> `4_dashboard/dashboard.py` (done, boot-tested)

## Running it yourself

### Prerequisites
```
pip install paho-mqtt scikit-learn pandas joblib streamlit web3
sudo apt install mosquitto mosquitto-clients      # or: docker run -p 1883:1883 eclipse-mosquitto
npm install                                        # inside 3_blockchain_bridge/, needs solc + ethers + hardhat
```

### 1. Live simulator + dashboard (the mentor-demo path)
```
mosquitto -d -p 1883
cd 1_live_simulator
python3 swarm_simulator.py --num-uavs 5 --hz 2
```
In another terminal:
```
cd 4_dashboard
streamlit run dashboard.py
```
While it's running, trigger an attack live (from a third terminal, or the
dashboard's own "Inject" button):
```
cd 1_live_simulator
python3 attack_cli.py UAV-2 spoofing
```
Watch UAV-2's GPS-deviation line jump and its status flip to ATTACK on the
dashboard within ~1 second.

### 2. Generate a labelled dataset + train/evaluate models
```
cd 1_live_simulator
python3 generate_dataset.py --out ../2_dataset_and_models/dataset.csv --duration 400 --hz 5

cd ../2_dataset_and_models
python3 train_models.py --data dataset.csv --out-dir models
```
Produces `models/metrics_report.md` with precision/recall/F1/ROC-AUC for
both models, plus a per-attack-type recall breakdown.

### 3. Blockchain bridge (proves the full loop closes)
```
cd 3_blockchain_bridge
npm install
node compile.js                 # compiles TrustManagerLite.sol via solc (no external download)
npx hardhat node                # separate terminal, leave running
node scripts/deploy.js          # deploys, writes build/deployment.json
python3 trust_bridge.py --spoofing
```
Expect output like:
```
[trust_bridge] trust score: 100 -> 60  (isTrusted=True)
```
That's a real transaction against a real (locally deployed) contract, not
a printed number.

## Honest gaps - what this slice is NOT yet

- **Not connected to your actual Phase 1 `TrustManager.sol` deployment** -
  `TrustManagerLite.sol` here reimplements its scoring logic for a
  self-contained test. Swapping in your real contract's address + ABI
  (from `artifacts/contracts/TrustManager.sol/TrustManager.json` in your
  Phase 1 Hardhat project) into `trust_bridge.py` is a same-day task, not
  a redesign.
- **No FL / gossip aggregation yet** - the models here are trained
  centrally offline on one machine's dataset, not federated across
  simulated UAVs. That's the next milestone (see `Tool_Justification.md`
  section 4 for the planned Flower-baseline-vs-custom-gossip approach).
- **Simulator uses a simplified circular flight path**, not true flight
  dynamics - acceptable for now since the security signal lives in the
  behavioural metrics, but flagged as a known simplification.
- **Autoencoder's 100% recall is on fairly separable synthetic attacks** -
  see the honesty note in `Tool_Justification.md` section 3 before
  presenting that number as a finished result.

## Suggested framing for the mentor meeting

Don't lead with "we built X, Y, Z." Lead with: *"Here's the live pipeline
running"* (open the dashboard, inject an attack, watch it flow through) -
*then* walk through the justification doc for why each piece was chosen,
and be upfront about the three gaps above as the explicit next sprint.
That combination (working demo + honest gap list) is a stronger signal of
progress than a longer list of finished-sounding claims.
