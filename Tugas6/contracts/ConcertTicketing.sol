// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import "@openzeppelin/contracts/token/ERC721/extensions/ERC721URIStorage.sol";
import "@openzeppelin/contracts/token/ERC721/IERC721.sol";
import "@openzeppelin/contracts/token/ERC721/utils/ERC721Utils.sol";
import "@openzeppelin/contracts/utils/ReentrancyGuard.sol";

/// @title ConcertTicketing
/// @notice Prototipe tiket konser sebagai NFT ERC-721 dengan URI metadata per token.
/// @dev Promotor membuat tiket, menunjuk petugas gerbang, dan mengubah status
///      sampai SOLD. Petugas gerbang menetapkan VALIDATED, CHECKED_IN, dan USED.
///      Pembeli membeli tiket ON_SALE dengan ETH; setelah itu hanya satu
///      transfer hadiah ke wallet pribadi yang diperbolehkan.
contract ConcertTicketing is ERC721URIStorage, ReentrancyGuard {
    // ---------------------------------------------------------------------
    // Tipe data
    // ---------------------------------------------------------------------
    enum Status {
        CREATED,     // 0
        APPROVED,    // 1
        ON_SALE,     // 2
        SOLD,        // 3
        VALIDATED,   // 4
        CHECKED_IN,  // 5
        USED,        // 6
        CANCELLED    // 7
    }

    struct Ticket {
        uint256 id;
        string eventName;
        string category;
        uint256 price;
        uint256 quota;
        uint256 date;
        Status status;
        uint256 timestamp;
        bool transferredOnce; // true setelah kepemilikan pernah pindah dari promotor ke pembeli
    }

    struct History {
        string action;
        address actor;
        address owner;
        Status status;
        uint256 timestamp;
    }

    // ---------------------------------------------------------------------
    // Penyimpanan
    // ---------------------------------------------------------------------
    address public promoter;
    mapping(address => bool) public isGate; // petugas gerbang (VALIDATED, CHECKED_IN, USED)
    uint256 private nextTokenId = 1;

    mapping(uint256 => Ticket) private tickets;
    mapping(uint256 => History[]) private histories;
    // Setiap pemanggilan createTicket menerbitkan satu NFT. Kuota dibagi
    // bersama oleh tiket dengan event, kategori, harga, dan tanggal yang sama.
    mapping(bytes32 => uint256) public issuedCount;
    mapping(bytes32 => uint256) public eventQuota;
    mapping(bytes32 => bool) private quotaInitialized;
    mapping(uint256 => bool) public refunded;
    mapping(uint256 => bool) public paymentClaimed;
    mapping(uint256 => address) public paymentRecipient;
    mapping(uint256 => bool) public giftTransferUsed;
    mapping(uint256 => TransferContext) private giftTransferContext;
    mapping(uint256 => bool) private purchaseTransferInProgress;

    struct TransferContext {
        address from;
        address to;
        bool active;
    }

    // Riwayat hanya bertambah pada lifecycle yang statusnya maju satu tahap,
    // transfer hadiah satu kali, dan pembatalan/refund satu kali.
    uint256 private constant MAX_HISTORY_ENTRIES = 16;

    // ---------------------------------------------------------------------
    // Event
    // ---------------------------------------------------------------------
    event TicketCreated(uint256 indexed ticketId, string eventName, address indexed owner, string uri);
    event StatusUpdated(uint256 indexed ticketId, Status status, address indexed actor);
    event TicketPurchased(uint256 indexed ticketId, address indexed buyer, uint256 price);
    event TicketGiftTransferred(uint256 indexed ticketId, address indexed from, address indexed to);
    event TicketCancelled(uint256 indexed ticketId, address indexed promoter);
    event TicketRefunded(uint256 indexed ticketId, address indexed buyer, uint256 amount);
    event PaymentClaimed(uint256 indexed ticketId, address indexed promoter, uint256 amount);
    event OwnershipTransferred(uint256 indexed ticketId, address indexed from, address indexed to);
    event PromoterChanged(address indexed oldPromoter, address indexed newPromoter);
    event GateSet(address indexed account, bool allowed);
    event TransferLocked(uint256 indexed ticketId, address indexed owner);

    // ---------------------------------------------------------------------
    // Konstruktor dan modifier
    // ---------------------------------------------------------------------
    constructor() ERC721("Concert Ticket", "CTIX") {
        promoter = msg.sender;
    }

    modifier onlyPromoter() {
        require(msg.sender == promoter, "Hanya promotor");
        _;
    }

    modifier ticketExists(uint256 _ticketId) {
        require(tickets[_ticketId].id != 0, "Tiket tidak ada");
        _;
    }

    // ---------------------------------------------------------------------
    // Administrasi
    // ---------------------------------------------------------------------
    function setPromoter(address _newPromoter) external onlyPromoter {
        require(_newPromoter != address(0), "Promotor invalid");
        address oldPromoter = promoter;
        promoter = _newPromoter;
        emit PromoterChanged(oldPromoter, _newPromoter);
    }

    /// @notice Promotor menunjuk atau mencabut petugas gerbang.
    function setGate(address _account, bool _allowed) external onlyPromoter {
        require(_account != address(0), "Alamat invalid");
        isGate[_account] = _allowed;
        emit GateSet(_account, _allowed);
    }

    /// @dev Siapa yang berwenang menetapkan status tujuan tertentu.
    ///      VALIDATED, CHECKED_IN, dan USED -> petugas gerbang;
    ///      status lainnya (APPROVED, ON_SALE, SOLD) -> promotor.
    function _isAuthorizedFor(Status _target, address _account) internal view returns (bool) {
        if (uint8(_target) >= uint8(Status.VALIDATED)) return isGate[_account];
        if (_target == Status.SOLD) return false; // SOLD hanya melalui purchaseTicket
        return _account == promoter;
    }

    /// @dev Jalur transfer bawaan ERC-721 diblokir. Perpindahan hanya melalui
    ///      pembelian resmi saat ON_SALE.
    function approve(address, uint256) public pure override(ERC721, IERC721) {
        revert("Approve diblokir: tiket tidak boleh dijual ulang");
    }

    function setApprovalForAll(address, bool) public pure override(ERC721, IERC721) {
        revert("Approve diblokir: tiket tidak boleh dijual ulang");
    }

    // ---------------------------------------------------------------------
    // 1. Membuat tiket (hanya promotor)
    // ---------------------------------------------------------------------
    function createTicket(
        string calldata _eventName,
        string calldata _category,
        uint256 _price,
        uint256 _quota,
        uint256 _date,
        string calldata _tokenURI
    ) external onlyPromoter nonReentrant returns (uint256) {
        require(bytes(_eventName).length > 0, "Event kosong");
        require(bytes(_category).length > 0, "Kategori kosong");
        require(_price > 0, "Harga harus > 0");
        require(_quota > 0, "Kuota harus > 0");
        require(_date > block.timestamp, "Tanggal harus di masa depan");
        require(bytes(_tokenURI).length > 0, "URI metadata kosong");

        bytes32 saleKey = keccak256(abi.encode(_eventName, _category, _price, _date));
        if (!quotaInitialized[saleKey]) {
            eventQuota[saleKey] = _quota;
            quotaInitialized[saleKey] = true;
        } else {
            require(eventQuota[saleKey] == _quota, "Kuota event harus tetap sama");
        }
        require(issuedCount[saleKey] < eventQuota[saleKey], "Kuota tiket habis");
        issuedCount[saleKey]++;

        uint256 tokenId = nextTokenId;
        nextTokenId++;
        // TAMBAHAN: penghitung selalu konsisten dengan tiket yang diterbitkan
        assert(nextTokenId == tokenId + 1);

        tickets[tokenId] = Ticket({
            id: tokenId,
            eventName: _eventName,
            category: _category,
            price: _price,
            quota: _quota,
            date: _date,
            status: Status.CREATED,
            timestamp: block.timestamp,
            transferredOnce: false
        });

        // Siapkan seluruh state dan log sebelum callback penerima ERC-721.
        // Pemeriksaan penerima tetap dilakukan setelah efek transaksi lengkap.
        _mint(msg.sender, tokenId);
        _setTokenURI(tokenId, _tokenURI);
        _addHistory(tokenId, "TICKET_CREATED");
        emit TicketCreated(tokenId, _eventName, msg.sender, _tokenURI);
        ERC721Utils.checkOnERC721Received(
            msg.sender, address(0), msg.sender, tokenId, bytes("")
        );

        return tokenId;
    }

    // ---------------------------------------------------------------------
    // 2. Mengubah status (maju satu tahap, oleh pihak yang berwenang)
    //    Urutan cek: tiket ada -> berwenang -> transisi.
    //    Promotor: APPROVED, ON_SALE, SOLD
    //    Petugas gerbang: VALIDATED, CHECKED_IN, USED
    // ---------------------------------------------------------------------
    function updateStatus(uint256 _ticketId, Status _status)
        external
        ticketExists(_ticketId)
    {
        require(_status != Status.CANCELLED, "Gunakan fungsi cancelTicket");
        require(_isAuthorizedFor(_status, msg.sender), "Tidak berwenang untuk status ini");

        Ticket storage ticket = tickets[_ticketId];
        require(ticket.status != Status.CANCELLED, "Tiket dibatalkan");
        require(ticket.status != Status.USED, "Tiket sudah USED");
        require(
            uint8(_status) == uint8(ticket.status) + 1,
            "Status harus maju satu tahap"
        );

        Status oldStatus = ticket.status; // TAMBAHAN
        ticket.status = _status;
        ticket.timestamp = block.timestamp;
        // TAMBAHAN: tahap hanya boleh maju
        assert(uint8(ticket.status) > uint8(oldStatus));
        _addHistory(_ticketId, "STATUS_UPDATED");
        emit StatusUpdated(_ticketId, _status, msg.sender);
    }

    // ---------------------------------------------------------------------
    // 3. Pembelian tiket melalui transaksi blockchain
    //    Pembelian hanya dari promotor saat ON_SALE dan harga harus tepat.
    // ---------------------------------------------------------------------
    function purchaseTicket(uint256 _ticketId)
        external
        payable
        ticketExists(_ticketId)
    {
        Ticket storage ticket = tickets[_ticketId];
        require(ticket.status == Status.ON_SALE, "Tiket belum dijual");
        require(block.timestamp < ticket.date, "Penjualan tiket sudah ditutup");
        require(ownerOf(_ticketId) == promoter, "Tiket bukan milik promotor");
        require(msg.sender != promoter, "Promotor tidak dapat membeli tiket sendiri");
        require(!isGate[msg.sender], "Petugas gerbang harus membeli dengan wallet pribadi");
        require(
            msg.value == ticket.price,
            "Jumlah pembayaran harus sama dengan harga tiket"
        );

        // Ubah state sebelum mengirim ETH agar pembelian bersifat atomik.
        paymentRecipient[_ticketId] = promoter;
        ticket.status = Status.SOLD;
        ticket.timestamp = block.timestamp;
        purchaseTransferInProgress[_ticketId] = true;
        _transfer(promoter, msg.sender, _ticketId);
        purchaseTransferInProgress[_ticketId] = false;
        _addHistory(_ticketId, "TICKET_PURCHASED");
        emit TicketPurchased(_ticketId, msg.sender, msg.value);

    }

    /// @notice Pemilik dapat mengirim tiket ke orang lain satu kali tanpa pembayaran.
    ///         Hanya berlaku setelah pembelian, sebelum konser, dan sebelum validasi.
    function transferTicket(uint256 _ticketId, address _to)
        external
        ticketExists(_ticketId)
        nonReentrant
    {
        Ticket storage ticket = tickets[_ticketId];
        require(ownerOf(_ticketId) == msg.sender, "Bukan pemilik tiket");
        require(ticket.status == Status.SOLD, "Transfer hanya boleh sebelum validasi");
        require(block.timestamp < ticket.date, "Transfer tiket sudah ditutup");
        require(_to != address(0) && _to != msg.sender, "Alamat tujuan invalid");
        require(_to != promoter && !isGate[_to], "Penerima harus wallet pribadi, bukan promotor/petugas gerbang");
        require(!giftTransferUsed[_ticketId], "Jatah transfer tiket sudah digunakan");

        // Tandai lebih dulu agar jalur ERC-721 standar tidak bisa menyiasati batas.
        giftTransferUsed[_ticketId] = true;
        giftTransferContext[_ticketId] = TransferContext({from: msg.sender, to: _to, active: true});
        _safeTransfer(msg.sender, _to, _ticketId, "");
        emit TicketGiftTransferred(_ticketId, msg.sender, _to);
    }

    /// @notice Promotor membatalkan satu tiket sebelum konser/check-in.
    function cancelTicket(uint256 _ticketId)
        external
        onlyPromoter
        ticketExists(_ticketId)
    {
        Ticket storage ticket = tickets[_ticketId];
        require(ticket.status != Status.CANCELLED, "Tiket sudah dibatalkan");
        require(ticket.status != Status.CHECKED_IN && ticket.status != Status.USED, "Tiket sudah check-in/dipakai");
        require(block.timestamp < ticket.date, "Tiket hanya dapat dibatalkan sebelum konser");
        ticket.status = Status.CANCELLED;
        ticket.timestamp = block.timestamp;
        _addHistory(_ticketId, "TICKET_CANCELLED");
        emit TicketCancelled(_ticketId, msg.sender);
    }

    /// @notice Pemilik tiket SOLD yang dibatalkan dapat mengambil refund penuh.
    function refundTicket(uint256 _ticketId)
        external
        ticketExists(_ticketId)
    {
        Ticket storage ticket = tickets[_ticketId];
        require(ticket.status == Status.CANCELLED, "Tiket belum dibatalkan");
        require(tickets[_ticketId].transferredOnce, "Tiket ini belum dibeli");
        require(ownerOf(_ticketId) == msg.sender, "Hanya pembeli tiket dapat meminta refund");
        require(!refunded[_ticketId], "Refund sudah dibayarkan");

        refunded[_ticketId] = true;
        ticket.timestamp = block.timestamp;
        _addHistory(_ticketId, "TICKET_REFUNDED");
        (bool paid, ) = payable(msg.sender).call{value: ticket.price}("");
        require(paid, "Pengiriman refund gagal");
        emit TicketRefunded(_ticketId, msg.sender, ticket.price);
    }

    /// @notice Promotor dapat mengambil pembayaran hanya setelah tanggal konser.
    function claimPayment(uint256 _ticketId)
        external
        ticketExists(_ticketId)
    {
        Ticket storage ticket = tickets[_ticketId];
        require(msg.sender == paymentRecipient[_ticketId], "Hanya promotor saat penjualan dapat mengambil pembayaran");
        require(ticket.transferredOnce, "Tiket belum terjual");
        require(ticket.status != Status.CANCELLED, "Tiket dibatalkan; pembeli berhak refund");
        require(block.timestamp >= ticket.date, "Pembayaran ditahan sampai tanggal konser");
        require(!paymentClaimed[_ticketId], "Pembayaran sudah diambil");

        paymentClaimed[_ticketId] = true;
        (bool paid, ) = payable(msg.sender).call{value: ticket.price}("");
        require(paid, "Pengiriman pembayaran gagal");
        emit PaymentClaimed(_ticketId, msg.sender, ticket.price);
    }

    /// @dev Pengaman untuk semua jalur transfer, termasuk transferFrom dan
    ///      safeTransferFrom bawaan ERC-721. Riwayat dan event dicatat di sini
    ///      agar semua jalur transfer terekam. Jika require gagal, seluruh
    ///      transaksi dibatalkan.
    function _update(address to, uint256 tokenId, address auth)
        internal
        override
        returns (address)
    {
        // Semua transfer ERC-721 langsung diblokir. Transfer hadiah hanya
        // diizinkan untuk pasangan from/to yang sedang diproses, lalu izinnya
        // dikonsumsi sebelum callback penerima dijalankan.
        if (to != address(0) && _ownerOf(tokenId) != address(0)) {
            TransferContext storage context = giftTransferContext[tokenId];
            bool authorizedGiftTransfer = context.active
                && context.from == _ownerOf(tokenId)
                && context.to == to;
            require(
                purchaseTransferInProgress[tokenId] || authorizedGiftTransfer,
                "Gunakan pembelian atau transfer tiket resmi"
            );
            if (authorizedGiftTransfer) delete giftTransferContext[tokenId];
        }

        address from = super._update(to, tokenId, auth);

        if (from != address(0) && to != address(0)) {
            require(
                uint8(tickets[tokenId].status) < uint8(Status.CHECKED_IN),
                "Tiket sudah check-in/dipakai"
            );
            bool initialPurchase = !tickets[tokenId].transferredOnce;
            if (initialPurchase) tickets[tokenId].transferredOnce = true;
            tickets[tokenId].timestamp = block.timestamp;
            _addHistory(tokenId, "OWNERSHIP_TRANSFERRED");
            emit OwnershipTransferred(tokenId, from, to);
            if (!initialPurchase) emit TransferLocked(tokenId, to);
        }

        return from;
    }

    // ---------------------------------------------------------------------
    // 4. Melihat data tiket
    // ---------------------------------------------------------------------
    function getTicket(uint256 _ticketId)
        external
        view
        ticketExists(_ticketId)
        returns (Ticket memory ticket, address ticketOwner, string memory metadataURI)
    {
        ticket = tickets[_ticketId];
        ticketOwner = ownerOf(_ticketId);
        metadataURI = tokenURI(_ticketId);
    }

    function getOwner(uint256 _ticketId)
        external
        view
        ticketExists(_ticketId)
        returns (address)
    {
        return ownerOf(_ticketId);
    }

    function totalTickets() external view returns (uint256) {
        return nextTokenId - 1;
    }

    // ---------------------------------------------------------------------
    // 5. Melihat riwayat (dari terbaru ke terlama)
    // ---------------------------------------------------------------------
    function getHistory(uint256 _ticketId)
        external
        view
        ticketExists(_ticketId)
        returns (History[] memory)
    {
        History[] storage h = histories[_ticketId];
        uint256 len = h.length;
        require(len <= MAX_HISTORY_ENTRIES, "Riwayat melebihi batas");
        History[] memory result = new History[](len);
        for (uint256 i = 0; i < len; i++) {
            result[i] = h[len - 1 - i];
        }
        return result;
    }

    // ---------------------------------------------------------------------
    // Internal
    // ---------------------------------------------------------------------
    function _addHistory(uint256 _ticketId, string memory _action) internal {
        Ticket storage ticket = tickets[_ticketId];
        require(histories[_ticketId].length < MAX_HISTORY_ENTRIES, "Riwayat penuh");
        histories[_ticketId].push(
            History({
                action: _action,
                actor: msg.sender,
                owner: ownerOf(_ticketId),
                status: ticket.status,
                timestamp: block.timestamp
            })
        );
    }
}
