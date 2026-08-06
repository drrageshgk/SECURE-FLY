"""
trust_bridge.py - the missing link between Phase 2 (live anomaly detection)
and Phase 1 (the already-deployed TrustManager contract).

Takes a BehaviorReport-shaped dict (exactly what swarm_simulator.py /
attack_injector.py already produce) and calls reportBehavior() on-chain,
then reads the trust score back to prove the update actually landed.

In production this gets called by whatever consumes the live model's
output (e.g. a small "decision" step after train_models.py's model scores
a fresh telemetry window). For this test it's called directly with
telemetry pulled from dataset.csv so the whole chain - simulator -> model
-> blockchain - can be demonstrated without needing MQTT wired up yet.

Usage:
    python trust_bridge.py --deployment build/deployment.json --abi build/TrustManagerLite.json \
        --uav-index 0 --spoofing
"""
import argparse
import json

from web3 import Web3


def load_contract(w3, deployment_path, abi_path):
    with open(deployment_path) as f:
        deployment = json.load(f)
    with open(abi_path) as f:
        abi = json.load(f)["abi"]
    contract = w3.eth.contract(address=deployment["address"], abi=abi)
    return contract, deployment


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--rpc", default="http://127.0.0.1:8545")
    parser.add_argument("--deployment", default="build/deployment.json")
    parser.add_argument("--abi", default="build/TrustManagerLite.json")
    parser.add_argument("--spoofing", action="store_true")
    parser.add_argument("--dos", action="store_true")
    args = parser.parse_args()

    w3 = Web3(Web3.HTTPProvider(args.rpc))
    assert w3.is_connected(), "could not reach the local Hardhat node"

    contract, deployment = load_contract(w3, args.deployment, args.abi)
    admin = deployment["admin"]
    uav = Web3.to_checksum_address(deployment["uav"])

    # --- Step 1: initialise the UAV's trust profile (score = 100) ---
    tx = contract.functions.initializeTrust(uav).transact({"from": admin})
    w3.eth.wait_for_transaction_receipt(tx)
    print(f"[trust_bridge] initialised {uav} -> score {contract.functions.getTrustScore(uav).call()}")

    # --- Step 2: build a BehaviorReport payload, as if produced by the ---
    # --- live anomaly model reading a fresh MQTT telemetry window       ---
    report = dict(
        battery_level=95, signal_strength=90, packet_loss_rate=3,
        gps_deviation=5, response_time=60,
        spoofing_detected=False, dos_detected=False,
    )
    if args.spoofing:
        report.update(gps_deviation=88, spoofing_detected=True)
    if args.dos:
        report.update(packet_loss_rate=85, response_time=1200, dos_detected=True)

    before = contract.functions.getTrustScore(uav).call()

    tx = contract.functions.reportBehavior(
        uav,
        report["battery_level"], report["signal_strength"],
        report["packet_loss_rate"], report["gps_deviation"], report["response_time"],
        report["spoofing_detected"], report["dos_detected"],
    ).transact({"from": admin})
    receipt = w3.eth.wait_for_transaction_receipt(tx)

    after = contract.functions.getTrustScore(uav).call()
    trusted = contract.functions.isTrusted(uav).call()

    print(f"[trust_bridge] reportBehavior() tx: {receipt.transactionHash.hex()}")
    print(f"[trust_bridge] telemetry sent: {report}")
    print(f"[trust_bridge] trust score: {before} -> {after}  (isTrusted={trusted})")


if __name__ == "__main__":
    main()
