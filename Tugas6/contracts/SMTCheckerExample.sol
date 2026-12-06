// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

/// @notice Small verification example for the ticket quota invariant.
/// @dev Mirrors the createTicket rule: issuing one ticket must not exceed quota.
contract SMTCheckerExample {
    function nextIssuedCount(uint256 issuedCount, uint256 quota)
        external
        pure
        returns (uint256 nextCount)
    {
        require(quota > 0, "Kuota harus positif");
        require(issuedCount < quota, "Kuota tiket habis");

        nextCount = issuedCount + 1;
        assert(nextCount <= quota);
    }
}
