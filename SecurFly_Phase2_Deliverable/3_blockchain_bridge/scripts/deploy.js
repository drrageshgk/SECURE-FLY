const fs = require("fs");
const path = require("path");
const { ethers } = require("ethers");

async function main() {
  const { abi, bytecode } = JSON.parse(
    fs.readFileSync(path.join(__dirname, "..", "build", "TrustManagerLite.json"), "utf8")
  );

  const provider = new ethers.JsonRpcProvider("http://127.0.0.1:8545");
  const signer = await provider.getSigner(0);        // hardhat default funded account (admin)
  const uavAddress = (await provider.getSigner(1)).address; // stand-in for a UAV's address

  const factory = new ethers.ContractFactory(abi, bytecode, signer);
  const contract = await factory.deploy();
  await contract.waitForDeployment();

  const deployInfo = {
    address: await contract.getAddress(),
    admin: await signer.getAddress(),
    uav: uavAddress,
  };
  fs.writeFileSync(
    path.join(__dirname, "..", "build", "deployment.json"),
    JSON.stringify(deployInfo, null, 2)
  );
  console.log("Deployed TrustManagerLite at:", deployInfo.address);
  console.log("Admin:", deployInfo.admin);
  console.log("UAV under test:", deployInfo.uav);
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
