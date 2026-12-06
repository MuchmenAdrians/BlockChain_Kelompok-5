const { expect } = require("chai");
const { ethers } = require("hardhat");

describe("ConcertTicketing transfer callback protection", function () {
  async function deploySale() {
    const [promoter, buyer, target] = await ethers.getSigners();
    const Ticket = await ethers.getContractFactory("ConcertTicketing");
    const ticket = await Ticket.deploy();
    const Receiver = await ethers.getContractFactory("ReentrantTransferReceiver");
    const receiver = await Receiver.deploy(await ticket.getAddress());

    const latest = await ethers.provider.getBlock("latest");
    const eventDate = latest.timestamp + 3600;
    const price = ethers.parseEther("0.1");

    await ticket.createTicket("Konser Uji", "Reguler", price, 1, eventDate, "ipfs://ticket-1");
    await ticket.updateStatus(1, 1); // APPROVED
    await ticket.updateStatus(1, 2); // ON_SALE
    await ticket.connect(buyer).purchaseTicket(1, { value: price });

    return { ticket, receiver, promoter, buyer, target, price };
  }

  it("blocks transferFrom reentry during the safe-transfer callback", async function () {
    const { ticket, receiver, buyer, target } = await deploySale();
    await receiver.setReentryTarget(target.address);

    await ticket.connect(buyer).transferTicket(1, await receiver.getAddress());

    expect(await receiver.reentrySucceeded()).to.equal(false);
    expect(await ticket.ownerOf(1)).to.equal(await receiver.getAddress());
    expect(await ticket.ownerOf(1)).not.to.equal(target.address);
    expect(await ticket.giftTransferUsed(1)).to.equal(true);
  });

});
