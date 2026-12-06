const fs = require("fs");
const path = require("path");
const solc = require("solc");
const smtchecker = require("solc/smtchecker");
const smtsolver = require("solc/smtsolver");

const z3 = smtsolver.availableSolvers.find((solver) => solver.name === "z3");
if (!z3) {
  console.error("Z3 belum ditemukan. Tambahkan folder z3.exe ke PATH pada terminal ini.");
  process.exit(1);
}

const sourcePath = path.join(__dirname, "..", "contracts", "SMTCheckerExample.sol");
const sourceName = "contracts/SMTCheckerExample.sol";
const input = {
  language: "Solidity",
  sources: {
    [sourceName]: { content: fs.readFileSync(sourcePath, "utf8") },
  },
  settings: {
    modelChecker: {
      engine: "chc",
      solvers: ["smtlib2"],
      targets: ["assert", "underflow", "overflow", "divByZero", "outOfBounds"],
      timeout: 20000,
      contracts: { [sourceName]: ["SMTCheckerExample"] },
      showProvedSafe: true,
      showUnproved: true,
    },
    outputSelection: { "*": { "*": ["abi"] } },
  },
};

const output = JSON.parse(
  solc.compile(JSON.stringify(input), {
    smtSolver: smtchecker.smtCallback(smtsolver.smtSolver, z3),
  })
);

for (const diagnostic of output.errors || []) {
  console.log(diagnostic.formattedMessage);
}

if ((output.errors || []).some((diagnostic) => diagnostic.severity === "error")) {
  process.exitCode = 1;
}
