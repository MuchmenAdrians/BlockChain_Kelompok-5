// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import "@openzeppelin/contracts/token/ERC721/IERC721Receiver.sol";
import "@openzeppelin/contracts/token/ERC721/IERC721.sol";

/// @dev Mock kontrak penerima untuk menguji callback transfer NFT.
contract ReentrantTransferReceiver is IERC721Receiver {
    IERC721 public immutable ticket;
    address public reentryTarget;
    bool public reentrySucceeded;

    constructor(address ticketAddress) {
        ticket = IERC721(ticketAddress);
    }

    function setReentryTarget(address target) external {
        reentryTarget = target;
    }

    function onERC721Received(address, address, uint256 tokenId, bytes calldata)
        external
        returns (bytes4)
    {
        try ticket.transferFrom(address(this), reentryTarget, tokenId) {
            reentrySucceeded = true;
        } catch {
            reentrySucceeded = false;
        }
        return IERC721Receiver.onERC721Received.selector;
    }
}
