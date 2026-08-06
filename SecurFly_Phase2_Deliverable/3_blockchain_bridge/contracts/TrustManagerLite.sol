// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/// @notice Trimmed-down stand-in for TrustManager.sol (Phase 1), used here
/// only to prove the Python -> web3.py -> smart contract bridge works live.
/// Scoring logic mirrors Section 4.4.3 of the Phase 1 report exactly, so
/// this can be swapped for the real TrustManager.sol deployment address
/// with no changes to the Python side.
contract TrustManagerLite {
    address public admin;

    mapping(address => uint256) public trustScore;
    mapping(address => bool) public isFlagged;
    mapping(address => bool) public isInitialized;

    event TrustScoreUpdated(address indexed uav, uint256 oldScore, uint256 newScore, string reportType);
    event UAVFlagged(address indexed uav, uint256 score);

    modifier onlyAdmin() {
        require(msg.sender == admin, "not admin");
        _;
    }

    constructor() {
        admin = msg.sender;
    }

    function initializeTrust(address uav) external onlyAdmin {
        trustScore[uav] = 100;
        isFlagged[uav] = false;
        isInitialized[uav] = true;
    }

    function reportBehavior(
        address uav,
        uint256 batteryLevel,
        uint256 signalStrength,
        uint256 packetLossRate,
        uint256 gpsDeviation,
        uint256 responseTime,
        bool spoofingDetected,
        bool dosDetected
    ) external onlyAdmin {
        require(isInitialized[uav], "uav not initialized");
        uint256 oldScore = trustScore[uav];
        uint256 score = oldScore;
        string memory reportType = "NORMAL";

        if (spoofingDetected) {
            score = score > 40 ? score - 40 : 0;
            reportType = "ATTACK";
        } else if (dosDetected) {
            score = score > 35 ? score - 35 : 0;
            reportType = "ATTACK";
        } else if (packetLossRate > 60 || gpsDeviation > 60) {
            score = score > 20 ? score - 20 : 0;
            reportType = "WARNING";
        } else if (packetLossRate > 30 || gpsDeviation > 30) {
            score = score > 10 ? score - 10 : 0;
            reportType = "WARNING";
        } else if (batteryLevel > 50 && signalStrength > 60) {
            score = score + 2 > 100 ? 100 : score + 2;
        }

        trustScore[uav] = score;
        emit TrustScoreUpdated(uav, oldScore, score, reportType);

        if (score < 30 && !isFlagged[uav]) {
            isFlagged[uav] = true;
            emit UAVFlagged(uav, score);
        }
    }

    function getTrustScore(address uav) external view returns (uint256) {
        return trustScore[uav];
    }

    function isTrusted(address uav) external view returns (bool) {
        return trustScore[uav] >= 30 && !isFlagged[uav];
    }
}
