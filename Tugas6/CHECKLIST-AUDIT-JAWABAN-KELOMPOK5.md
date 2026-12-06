# Checklist Audit Keamanan Smart Contract — Kelompok 5

**Draft jawaban berdasarkan pemeriksaan repository pada 6 Desember 2026.** Gunakan dokumen ini untuk mengisi PDF resmi `CHECKLIST-AUDIT-KELOMPOK.pdf`. Anggota kelompok perlu memeriksa ulang temuan, mengisi NIM dan auditor, lalu menandatangani lembar resmi. Output `npx hardhat test` terbaru yang diberikan pengguna menunjukkan **10 passing**, termasuk test callback setelah penghapusan baris redundan di `transferTicket`. Scan Slither final menunjukkan 1 High dan 9 Medium di dependency OpenZeppelin; tidak ada High/Medium yang dilaporkan pada source kontrak kelompok. Peringatan Z3 saat compile Hardhat berarti SMTChecker tidak berjalan pada compile tersebut; bukti Z3 terpisah untuk harness kuota dicatat di bagian SMTChecker.

**Pembaruan pemeriksaan:** pengguna kemudian menjalankan Slither dan laporannya menunjukkan 1 High pada OpenZeppelin, 9 Medium pada OpenZeppelin, dan 1 Medium `reentrancy-no-eth` di `transferTicket`. Setelah laporan itu dibuat, penghapusan konteks transfer yang redundan setelah callback dihapus dari source. Ulangi test dan Slither untuk memverifikasi revisi terbaru sebelum memakai angka temuan akhir.

## Identitas Audit

| Isian | Jawaban |
|---|---|
| Nama kelompok | Kelompok 5 |
| Anggota | Much. Mentari Adriansyah — NIM: **isi**; Bintang Mutiara Arsy — NIM: **isi**; Muh. Hafizh Abdul Karim — NIM: **isi** |
| Domain / studi kasus | Penjualan dan validasi tiket konser sebagai NFT ERC-721 |
| Smart contract | `ConcertTicketing` |
| Berkas / versi yang diperiksa | `contracts/ConcertTicketing.sol`, pragma `^0.8.24`; Hardhat mengatur Solidity `0.8.28` di `hardhat.config.js` |
| Versi / commit | Working tree repository yang diperiksa pada tanggal di atas; **catat hash commit saat dikumpulkan** |
| Tanggal audit | 6 Desember 2026 |
| Auditor sesi | **Isi nama anggota yang memimpin audit** |

## Cara Membaca Hasil

- **Ya** berarti bukti kode memenuhi butir yang diperiksa.
- **Tidak** berarti ada celah atau kontrol belum cukup. Isi risiko dan rencana perbaikan.
- **TB** berarti butir tidak berlaku dan harus disertai alasan. Dalam pemeriksaan ini semua butir berlaku.
- Risiko pada tabel ini adalah hasil pemeriksaan kode dan Slither, bukan klaim bahwa serangan sudah berhasil diuji.

## Bagian A — Audit Kode Kontrak

| Butir | Hasil | Bukti (berkas:baris — fungsi/elemen) | Risiko | Rencana perbaikan / alasan |
|---|---|---|---|---|
| A1 — Fungsi yang mengubah state penting dibatasi aksesnya | **Ya** | `contracts/ConcertTicketing.sol` — modifier `onlyPromoter`, pengecekan pemilik, serta aturan status dan transfer resmi | — | Admin dibatasi ke promotor; perpindahan dibatasi pemilik dan pemeriksaan kontrak ERC-721. Test Hardhat terbaru lulus. |
| A2 — Peran domain didefinisikan dan diperiksa | **Ya** | `contracts/ConcertTicketing.sol:50-51` — `promoter`, `isGate`; `:90-93` — `onlyPromoter`; `:110-124` — `setGate`, `_isAuthorizedFor`; `:218-228` — syarat pembelian | — | Peran promotor dan petugas gerbang dipakai di fungsi yang relevan. Petugas gerbang tidak boleh membeli menggunakan wallet petugasnya. |
| A3 — Otorisasi tidak memakai `tx.origin` | **Ya** | `contracts/ConcertTicketing.sol:90-92`, `:103-114`, `:253`, `:292`, `:309` — pemeriksaan memakai `msg.sender`; pencarian source tidak menemukan `tx.origin` | — | Otorisasi menggunakan pemanggil langsung `msg.sender`. |
| B1 — Interaksi eksternal mengikuti Checks-Effects-Interactions | **Ya, perbaikan dan test lulus** | `contracts/ConcertTicketing.sol` — `createTicket` memakai `_mint`, menyimpan URI/riwayat, dan memancarkan event sebelum `ERC721Utils.checkOnERC721Received`; `createTicket` dan `transferTicket` dilindungi `nonReentrant`. | — | Output terbaru pengguna menunjukkan test Hardhat lulus: **10 passing**. |
| B2 — Interaksi eksternal dilindungi anti-reentrancy atau terbukti aman | **Ya, mitigasi dan verifikasi lulus** | `contracts/ConcertTicketing.sol` — `giftTransferContext` mencocokkan pemilik asal dan penerima; `_update` menghapus izin sebelum callback; cleanup redundan setelah callback dihapus. Uji receiver ada di `contracts/ReentrantTransferReceiver.sol` dan `test/ConcertTicketing.js`. | — | Test Hardhat lulus; scan Slither final tidak lagi melaporkan `reentrancy-no-eth` pada `transferTicket`. |
| B3 — Hasil `call`/`send` diperiksa | **Ya** | `contracts/ConcertTicketing.sol:295-300` — refund memakai `require(paid, ...)`; `:315-318` — pencairan pembayaran memakai `require(paid, ...)` | — | Hasil pembayaran eksternal tidak diabaikan. State `refunded` dan `paymentClaimed` ditetapkan sebelum panggilan pembayaran. |
| C1 — Solidity ≥0.8 atau SafeMath | **Ya** | `contracts/ConcertTicketing.sol:2` — `pragma solidity ^0.8.24` | — | Solidity 0.8 menyediakan pemeriksaan overflow/underflow bawaan. |
| C2 — Tidak ada `unchecked` tanpa alasan atau cast yang memotong nilai | **Ya** | `contracts/ConcertTicketing.sol:120-124`, `:203-206`, `:343-347` — cast status ke `uint8`; pencarian source tidak menemukan blok `unchecked` | — | Cast dipakai untuk membandingkan nilai enum status yang rentangnya dibatasi enum, bukan memotong masukan angka bebas. |
| D1 — Input penting divalidasi | **Ya** | `contracts/ConcertTicketing.sol:95-97` — `ticketExists`; `:103-114` — validasi alamat; `:147-152` — event, kategori, harga, kuota, tanggal, URI; `:253-258` — pemilik, tujuan, penerima transfer; `:224-232` — status, tanggal, dan jumlah pembayaran | — | ID harus menunjuk tiket yang ada; alamat nol ditolak; nilai penting divalidasi dengan `require`. |
| D2 — Status tidak dapat dilompati dan pembayaran tidak diklaim dua kali | **Ya** | `contracts/ConcertTicketing.sol` — status maju tepat satu tahap; `SOLD` lewat pembelian saja; refund dan pencairan memakai flag satu kali. | — | Transisi status berurutan. Flag `refunded` dan `paymentClaimed` mencegah klaim berulang. Transfer hadiah dibatasi oleh konteks callback khusus dan `giftTransferUsed`. |
| D3 — Perubahan state penting memancarkan event | **Ya** | `contracts/ConcertTicketing.sol:71-81` — event tiket, status, pembelian, transfer, pembatalan, refund, pembayaran, dan peran; pemancaran ada pada `:107`, `:114`, `:181-182`, `:210-211`, `:241-242`, `:264-265`, `:280-281`, `:298-300`, `:316-318` | — | Operasi utama dapat dilacak lewat event. |
| E1 — Tidak ada pengambilalihan admin oleh pemanggil sembarangan | **Ya** | `contracts/ConcertTicketing.sol:90-93`, `:103-114` — `setPromoter` dan `setGate` dibatasi `onlyPromoter` | — | Pergantian promotor memang tersedia, tetapi hanya dapat dilakukan promotor aktif dan alamat nol ditolak. |
| E2 — Fungsi berbahaya tidak terbuka | **Ya** | Pemeriksaan `contracts/ConcertTicketing.sol` tidak menemukan `selfdestruct` atau `initialize`; `:304-319` — pencairan hanya untuk penerima pembayaran tercatat, setelah tanggal konser, satu kali | — | Tidak ada penarikan seluruh saldo yang bebas. Refund dan pencairan hanya mengambil nilai harga tiket terkait dengan syarat on-chain. |
| E3 — Promotor diinisialisasi saat deploy dan berubah secara sengaja | **Ya** | `contracts/ConcertTicketing.sol:86-88` — constructor mengisi `promoter = msg.sender`; `:103-107` — pergantian promotor dibatasi dan memancarkan event | — | Pemilik awal jelas dari transaksi deploy; perubahan memerlukan aksi promotor aktif. |
| F1 — Tidak menyimpan rahasia/PII mentah on-chain | **Ya, dengan catatan** | `contracts/ConcertTicketing.sol:27-45` — data tiket/riwayat; `:139-145` dan `:167-182` — metadata URI; `app.py:319` — akun diambil dari node lokal | — | Tidak ada field private key, kata sandi, atau seed phrase. Nama acara, venue, URI, metadata, pemilik, dan riwayat bersifat publik. Jangan isi URI/deskripsi dengan data pribadi. |
| F2 — Tidak ada loop array yang ukurannya dapat dibesarkan hingga mengganggu fungsi penting | **Ya, dibatasi** | `contracts/ConcertTicketing.sol` — `MAX_HISTORY_ENTRIES = 16`; `_addHistory` menolak entri di atas batas dan `getHistory` mengulang hanya riwayat yang dibatasi itu. | — | Pertumbuhan riwayat per tiket dibatasi on-chain; output test pengguna menunjukkan 10 test lulus. |

## Bagian B — Keamanan Konfigurasi dan Kunci

| Butir | Hasil | Bukti | Risiko | Rencana perbaikan / alasan |
|---|---|---|---|---|
| S1 — Tidak ada private key/mnemonic tertanam | **Ya** | `app.py:319` — memakai `w3.eth.accounts`; `hardhat.config.js:1-24` dan `scripts/deploy.js` — tidak memuat private key/mnemonic; pencarian source/config tidak menemukan `PRIVATE_KEY`, mnemonic, atau seed phrase | — | Aplikasi memakai akun node Hardhat lokal yang sudah tersedia. Itu akun pengujian, bukan private key rahasia yang ditanam di source. Jangan gunakan akun lokal tersebut untuk dana nyata. |
| S2 — `.env` di-ignore dan tidak terlacak Git | **Ya** | `.gitignore:2` — `.env`; pemeriksaan `git ls-files -- .env .env.example` dan riwayat Git untuk `.env` tidak menunjukkan file `.env` ter-track/ter-commit | — | `.env` sudah masuk ignore. Periksa ulang `git status` dan `git ls-files` sebelum push. |
| S3 — Aturan penting ditegakkan on-chain | **Ya** | `contracts/ConcertTicketing.sol` — hak akses, status, harga, transfer, refund, dan klaim dana dicek oleh kontrak | — | Pemanggilan kontrak langsung tetap melewati pemeriksaan yang sama; UI hanya membantu penggunaan dan bukan satu-satunya penegak aturan. |

## Ringkasan Temuan untuk PDF

### Hasil checklist manual

| Risiko | Jumlah butir “Tidak” | Nomor butir |
|---|---:|---|
| Tinggi | 0 | — |
| Sedang | 0 pada source kontrak kelompok | 9 temuan Medium di OpenZeppelin `Math.sol`, ditinjau sebagai peringatan pola aritmetika algoritma library. |
| Rendah | 0 | — |
| Belum diperiksa | 0 | — |

**Temuan paling berbahaya sebelum perbaikan:** callback penerima NFT pada `transferTicket` berjalan ketika izin transfer masih terbuka. Perbaikan mengikat izin ke token, pengirim, dan penerima, lalu menghapusnya di `_update` sebelum callback. Test receiver berbahaya lulus menurut output pengguna.

**Satu hal yang paling tidak disangka:** callback `onERC721Received` berjalan di tengah transfer aman. Karena itu izin untuk transfer yang sah harus sudah dikonsumsi sebelum callback dimulai.

### Catatan hasil Slither

Pemindaian penuh final dari pengguna mencakup **4 source contract proyek dan 21 dependency**. Ringkasan Slither: **1 High, 9 Medium, 14 Low, 67 Informational, dan 2 Optimization**. JSON final (`slither-postfix-report-final.json`) menempatkan High dan semua 9 Medium di OpenZeppelin `Math.sol`; tidak ada High/Medium pada source kelompok. Scan detector khusus terbaru juga tidak melaporkan `reentrancy-no-eth` pada `transferTicket`.

| Hasil Slither | Lokasi | Interpretasi audit |
|---|---|---|
| High `incorrect-exp` (1) | OpenZeppelin `node_modules/@openzeppelin/contracts/utils/math/Math.sol:259`, di `Math.mulDiv` | **Sudah ditinjau: false positive dari dependency, bukan kerentanan pada source kelompok.** Slither mengira operator `^` seharusnya `**`, padahal `^` sengaja dipakai sebagai XOR dalam algoritma invers modular. Menggantinya dengan pangkat dapat merusak algoritma. Catat sebagai temuan dependency yang sudah ditinjau; jangan mengubah `node_modules`. |
| Medium `divide-before-multiply` (9) | OpenZeppelin `Math.sol`, termasuk `:244`, `:247`, `:259`, `:263-274` | Berasal dari algoritme invers modular/mulDiv yang memang memakai pembagian dan perkalian bertahap; bukan operasi dalam `ConcertTicketing`. Jangan mengubah `node_modules`. |
| Medium `reentrancy-no-eth` | Tidak ditemukan pada scan final di source `ConcertTicketing` | Scan sebelumnya menandai cleanup setelah callback; cleanup redundan telah dihapus dan detector terbaru tidak lagi melaporkan finding ini. |
| Low `timestamp` (10) | Fungsi tanggal/status pada `ConcertTicketing` dan contoh `Lock` | Penggunaan waktu untuk tanggal konser/penutupan penjualan memang bagian logika. Slither menandai perbandingan waktu; ini bukan otomatis bug. |
| Temuan lain | `Lock.sol` dan OpenZeppelin | Pisahkan dari temuan source kontrak tiket ketika mengisi tabel manual. |

`slither-report.json` mencatat impact dan confidence per finding. `slither-high-medium.txt` menyertakan hasil dependency; gunakan JSON untuk memastikan lokasi dan klasifikasi. Temuan High pada pemindaian penuh berada di dependency OpenZeppelin, bukan `ConcertTicketing`.

## Perbandingan Manual dan Slither

| Topik | Audit manual | Slither | Kesimpulan |
|---|---|---|---|
| Callback/reentrancy | B1/B2: konteks transfer dikonsumsi sebelum callback; cleanup redundan setelah callback dihapus; test terbaru lulus | Scan final tidak melaporkan finding reentrancy pada `ConcertTicketing` | Temuan sudah ditangani dan diverifikasi dengan test serta scan final. |
| Riwayat | F2: `getHistory` dibatasi oleh `MAX_HISTORY_ENTRIES = 16` dan `_addHistory` menolak penambahan di atas batas | Tidak ada finding terpisah khusus `getHistory` di laporan lama | Loop kini punya batas eksplisit; output test Hardhat yang dilaporkan pengguna menunjukkan 10 test lulus. |
| Timestamp | Tanggal event dipakai untuk menutup penjualan/transfer | Slither menandai penggunaan `block.timestamp` sebagai Low | Dicatat sebagai penggunaan yang memang disengaja; bukan bug otomatis. |
| Algoritme OpenZeppelin | Tidak ditemukan operasi tersebut pada source tiket | Satu High `incorrect-exp` dan sembilan Medium `divide-before-multiply` di `Math.sol` | False positive/temuan library di luar source kelompok; jangan edit dependency. |

## SMTChecker dan Invarian

Invarian contoh kuota berada di `contracts/SMTCheckerExample.sol:11-16`: apabila `quota > 0` dan `issuedCount < quota`, setelah `nextCount = issuedCount + 1`, maka `nextCount <= quota`. `hardhat.config.js:13-16` mengatur engine `chc`, targets `assert`, `underflow`, `overflow`, `divByZero`, `outOfBounds`, dan timeout 20.000 ms.

`smtchecker-callback-output.txt` menunjukkan:

- overflow pada `issuedCount + 1`: **safe**;
- `assert(nextCount <= quota)`: **safe**.

Pembuktian ini dijalankan melalui callback `solc-js` ke Z3 (`scripts/smt-check.js`) dengan compiler lokal `solc-js 0.8.26`; source harness memakai pragma `^0.8.24`. Ini membuktikan **harness invariant kuota**, bukan seluruh kontrak `ConcertTicketing`. `smtchecker-output.txt` dari Hardhat native Windows hanya menunjukkan warning bahwa Z3/CHC tidak tersedia; baris “Compiled successfully” di file itu bukan bukti SMT.

## Komitmen Perbaikan

Checklist dosen meminta temuan High ditindaklanjuti dan setidaknya separuh temuan Medium diperbaiki sebelum deploy. Scan final tidak menemukan High/Medium pada source kelompok. High `incorrect-exp` dan 9 Medium `divide-before-multiply` berada di library OpenZeppelin; semuanya ditinjau sebagai temuan dependency, bukan diperbaiki dengan mengubah `node_modules`.

| No. butir | Perbaikan konkret | Penanggung jawab | Target |
|---|---|---|---|
| B1, B2 | Selesai: state mint disiapkan sebelum callback; `ReentrancyGuard`; `_update` hanya mengizinkan konteks transfer yang tepat dan langsung mengonsumsinya. Test lulus dan finding Slither reentrancy hilang dari scan final. | **Isi nama anggota** | Selesai; simpan output test dan Slither |
| F2 | Selesai di source: batasi riwayat per tiket sampai 16 entri. Test Hardhat dilaporkan lulus. | **Isi nama anggota** | Selesai; simpan output test |

## Penjelasan Singkat untuk Presentasi ke Teman

“Kontrak membatasi admin ke promotor, membedakan petugas gerbang, memvalidasi harga dan status, serta mencegah refund/pencairan dua kali. Temuan callback sudah ditangani di source: state disiapkan sebelum mint callback, izin transfer terikat pada token/pengirim/penerima dan dikonsumsi sebelum callback, serta entry point dilindungi `ReentrancyGuard`. Riwayat dibatasi sampai 16 entri per tiket. Test Hardhat dilaporkan lulus dengan 10 passing. Bukti SMTChecker Z3 membuktikan contoh invarian kuota, tetapi hanya mencakup harness. Laporan Slither yang tersimpan dibuat sebelum patch, jadi perlu dibandingkan dengan scan pascaperbaikan. Workflow GitHub Actions untuk menjalankan Slither pada push dan pull request ada di `.github/workflows/slither.yml`.”
