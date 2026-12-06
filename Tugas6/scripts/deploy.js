const hre = require("hardhat");
const fs = require("fs");
const path = require("path");

async function main() {
  console.log("Memulai deployment ConcertTicketing...");

  if (hre.network.name === "sepolia" && !process.env.DEPLOYER_PRIVATE_KEY) {
    throw new Error("DEPLOYER_PRIVATE_KEY belum diatur di .env");
  }

  const ContractFactory = await hre.ethers.getContractFactory("ConcertTicketing");

  // Constructor tidak membutuhkan argumen (deployer otomatis menjadi promotor)
  const contract = await ContractFactory.deploy();

  await contract.waitForDeployment();

  const contractAddress = await contract.getAddress();
  const networkInfo = await hre.ethers.provider.getNetwork();
  const deploymentTransaction = contract.deploymentTransaction();

  console.log("Deployment berhasil!");
  console.log("Alamat kontrak:", contractAddress);

  // Simpan alamat kontrak ke deployment.json
  const deploymentData = {
    contractName: "ConcertTicketing",
    address: contractAddress,
    network: hre.network.name,
    chainId: Number(networkInfo.chainId),
    transactionHash: deploymentTransaction ? deploymentTransaction.hash : null,
  };

  const deploymentPath = path.join(__dirname, "..", "deployment.json");

  fs.writeFileSync(deploymentPath, JSON.stringify(deploymentData, null, 2));

  console.log("Alamat kontrak disimpan ke deployment.json");
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
