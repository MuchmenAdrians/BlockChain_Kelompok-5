require("@nomicfoundation/hardhat-toolbox");
require("dotenv").config();

const sepoliaRpcUrl = process.env.SEPOLIA_RPC_URL;
const deployerPrivateKey = process.env.DEPLOYER_PRIVATE_KEY;

/** @type import('hardhat/config').HardhatUserConfig */
module.exports = {
  solidity: {
    version: "0.8.28",
    settings: {
      evmVersion: "cancun",
      optimizer: {
        enabled: true,
        runs: 200
      },
      modelChecker: {
        engine: "chc",
        targets: ["assert", "underflow", "overflow", "divByZero", "outOfBounds"],
        timeout: 20000
      }
    }
  },
  networks: {
    localhost: {
      url: "http://127.0.0.1:8545",
      chainId: 31337,
    },
    ...(sepoliaRpcUrl
      ? {
          sepolia: {
            url: sepoliaRpcUrl,
            chainId: 11155111,
            accounts: deployerPrivateKey ? [deployerPrivateKey] : [],
          },
        }
      : {})
  }
};
