<div align="center">

# 🎫 ConcertChain

### Tiket konser sebagai NFT yang bisa diterbitkan, dibeli, dipindahkan, dan diverifikasi di blockchain

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-UI-FF4B4B?logo=streamlit&logoColor=white)
![Web3.py](https://img.shields.io/badge/Web3.py-Blockchain%20reader-F16822)
![Solidity](https://img.shields.io/badge/Solidity-0.8.x-363636?logo=solidity&logoColor=white)
![Hardhat](https://img.shields.io/badge/Hardhat-Deploy%20%26%20test-FFF100?logo=hardhat&logoColor=black)
![ERC-721](https://img.shields.io/badge/Tiket-ERC--721-8B5CF6)

**Proyek blockchain Kelompok 5 · Informatika UIN Siber Syekh Nurjati Cirebon**

</div>

ConcertChain adalah aplikasi tiket konser berbasis NFT. Smart contract Solidity mengatur penerbitan, penjualan, pembatalan, refund, transfer terbatas, dan verifikasi tiket. Aplikasi Streamlit membaca data melalui Web3.py, sedangkan MetaMask menandatangani transaksi pengguna.

> Aplikasi ini ditujukan untuk demonstrasi di **Ethereum Sepolia testnet**. SepoliaETH adalah token uji, bukan uang sungguhan.

## Daftar isi

- [Fitur](#fitur)
- [Peran pengguna](#peran-pengguna)
- [Alur tiket](#alur-tiket)
- [Arsitektur](#arsitektur)
- [Persiapan](#persiapan)
- [Jalankan aplikasi](#jalankan-aplikasi)
- [Deploy kontrak ke Sepolia](#deploy-kontrak-ke-sepolia)
- [Panduan penggunaan](#panduan-penggunaan)
- [Deploy Streamlit secara online](#deploy-streamlit-secara-online)
- [Pengujian dan analisis](#pengujian-dan-analisis)
- [Keamanan dan batasan](#keamanan-dan-batasan)
- [Struktur proyek](#struktur-proyek)
- [Pemecahan masalah](#pemecahan-masalah)

## Fitur

- Menerbitkan tiket ERC-721 beserta event, kategori, kuota, tanggal, harga, dan metadata.
- Menjual tiket melalui transaksi blockchain. Harga yang dibayar ditahan kontrak sampai dapat dicairkan promotor.
- Membatasi fungsi berdasarkan peran promotor, petugas gerbang, dan pemilik tiket.
- Membatalkan tiket sebelum konser dan menyediakan refund untuk tiket terjual yang dibatalkan.
- Mengizinkan satu kali transfer hadiah gratis sebelum konser dan sebelum tiket divalidasi.
- Menampilkan daftar, detail, riwayat, QR, dan status tiket; data dibaca dari smart contract.

## Peran pengguna

| Peran | Hak dan batasan |
|---|---|
| **Promotor** | Wallet yang men-deploy kontrak menjadi promotor awal. Menerbitkan tiket, mengubah status ke `APPROVED` dan `ON_SALE`, menunjuk petugas, membatalkan tiket, dan mencairkan pembayaran setelah tanggal konser. |
| **Petugas gerbang** | Wallet yang ditunjuk promotor. Mengubah status ke `VALIDATED`, `CHECKED_IN`, dan `USED`. Wallet petugas tidak boleh membeli tiket. |
| **Pembeli/pemilik tiket** | Wallet selain promotor dan petugas. Membeli tiket yang dijual dan boleh menggunakan satu kali transfer hadiah sesuai aturan kontrak. |
| **Pengunjung** | Membaca informasi dan memeriksa tiket tanpa menandatangani transaksi. |

> Peran ditentukan oleh alamat wallet dan data smart contract, bukan dipilih dari menu peran. Setelah mengganti akun MetaMask, sambungkan ulang wallet di aplikasi.

## Alur tiket

Status maju satu tahap setiap kali. `SOLD` ditetapkan otomatis saat pembelian berhasil.

```mermaid
flowchart LR
    A[CREATED] -->|Promotor| B[APPROVED]
    B -->|Promotor| C[ON_SALE]
    C -->|Pembeli membayar| D[SOLD]
    D -->|Petugas gerbang| E[VALIDATED]
    E -->|Petugas gerbang| F[CHECKED_IN]
    F -->|Petugas gerbang| G[USED]
    A -. pembatalan sebelum konser .-> X[CANCELLED]
    B -. pembatalan sebelum konser .-> X
    C -. pembatalan sebelum konser .-> X
    D -. pembatalan sebelum check-in .-> X
    E -. pembatalan sebelum check-in .-> X
```

Jika tiket terjual dibatalkan sebelum konser, pemiliknya dapat meminta refund satu kali. Jika tiket tidak dibatalkan, promotor dapat mencairkan pembayaran setelah tanggal konser. Refund dan pencairan adalah transaksi blockchain dan tetap memerlukan gas.

## Arsitektur

```mermaid
flowchart LR
    U[Browser pengguna] --> S[Streamlit app.py]
    S -->|Baca melalui Web3.py dan JSON-RPC| R[Alchemy Sepolia RPC]
    R --> E[Ethereum Sepolia]
    E --> C[ConcertTicketing ERC-721]
    U --> M[MetaMask]
    M -->|Tandatangani transaksi tulis| E
```

Streamlit tidak menyimpan private key pengguna. Pembacaan data dilakukan melalui RPC; transaksi tulis harus disetujui di MetaMask.

## Persiapan

Perangkat yang diperlukan:

- Node.js versi LTS dan npm.
- Python 3.10 atau lebih baru.
- MetaMask di browser yang sama dengan aplikasi.
- Endpoint RPC Sepolia, misalnya dari Alchemy.
- SepoliaETH testnet untuk gas dan pembelian tiket.

Buka **Command Prompt** di Windows, lalu masuk ke folder proyek dan pasang dependensi:

```cmd
git clone https://github.com/MuchmenAdrians/BlockChain_Kelompok-5.git
cd BlockChain_Kelompok-5\Tugas6
npm install
py -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
```

## Jalankan aplikasi

### 1. Siapkan Streamlit Secrets lokal

Salin file contoh satu kali. Jika `secrets.toml` sudah ada, jangan salin ulang karena dapat menimpa isinya.

```cmd
if not exist .streamlit\secrets.toml copy .streamlit\secrets.toml.example .streamlit\secrets.toml
notepad .streamlit\secrets.toml
```

Isi dengan endpoint RPC **Sepolia** dan alamat kontrak yang benar:

```toml
SEPOLIA_RPC_URL = "https://eth-sepolia.g.alchemy.com/v2/API_KEY_ANDA"
CONTRACT_ADDRESS = "0xALAMAT_KONTRAK_SEPOLIA"
WALLETCONNECT_PROJECT_ID = "PROJECT_ID_WALLETCONNECT_ANDA"
```

Ganti ketiga nilai contoh dengan nilai proyekmu. `WALLETCONNECT_PROJECT_ID` diperlukan untuk membuka WalletConnect dari browser mobile. Alamat kontrak dapat dilihat di `deployment.json` setelah deploy. Jangan masukkan `DEPLOYER_PRIVATE_KEY` ke file ini.

### 2. Mulai Streamlit

```cmd
streamlit run app.py
```

Buka URL lokal yang ditampilkan di terminal, biasanya `http://localhost:8501`. Untuk aplikasi Sepolia ini **tidak perlu menjalankan** `npx hardhat node`; perintah itu membuat jaringan lokal dengan chain ID `31337`.

### 3. Sambungkan wallet

1. Pilih jaringan **Sepolia** dengan Chain ID **`11155111`**.
2. Pilih wallet yang ingin digunakan.
3. Klik **Sambungkan Wallet** di sidebar Streamlit.
4. Jika browser memiliki provider MetaMask, koneksi akan menggunakan provider tersebut.
5. Jika membuka aplikasi dari browser HP biasa, gunakan WalletConnect/QR untuk membuka MetaMask Mobile dan setujui koneksi.
6. Setiap transaksi perlu diperiksa dan disetujui lagi di wallet.

Nama jaringan saja tidak cukup; periksa chain ID-nya. Jika aplikasi melaporkan `31337`, wallet masih terhubung ke Hardhat lokal atau entri jaringan yang salah.

## Deploy kontrak ke Sepolia

> Lewati bagian ini jika kontrak sudah di-deploy dan alamatnya masih benar. Deploy ulang membuat kontrak baru dengan alamat baru; wallet yang men-deploy menjadi promotor awal.

### 1. Buat file `.env`

Buat `.env` di folder yang sama dengan `hardhat.config.js`:

```env
SEPOLIA_RPC_URL=https://eth-sepolia.g.alchemy.com/v2/API_KEY_ANDA
DEPLOYER_PRIVATE_KEY=0xPRIVATE_KEY_WALLET_TESTNET
```

Gunakan RPC Sepolia dan private key wallet testnet yang akan menjadi promotor. Private key harus diawali `0x` dan berisi 64 digit heksadesimal setelahnya. Jangan bagikan atau unggah `.env`, private key, atau recovery phrase ke GitHub.

### 2. Compile, uji, dan deploy

Pastikan wallet deployer memiliki SepoliaETH untuk gas. Jalankan:

```cmd
npx hardhat compile
npx hardhat test
npx hardhat run scripts/deploy.js --network sepolia
```

Catat alamat kontrak dan transaction hash dari terminal. Skrip juga menulis informasi deployment ke `deployment.json`. Masukkan alamat tersebut ke `CONTRACT_ADDRESS` di Streamlit Secrets.

`npx hardhat compile` hanya mengompilasi; `npx hardhat run scripts/deploy.js --network sepolia` mengirim transaksi deployment. Jangan jalankan deploy berulang kali kecuali memang ingin membuat kontrak baru.

## Panduan penggunaan

1. Sambungkan wallet promotor—alamat yang men-deploy kontrak.
2. Promotor membuka **Terbitkan Tiket** dan menerbitkan tiket.
3. Di **Kelola Status**, ubah status satu per satu ke `APPROVED` lalu `ON_SALE`.
4. Di **Wallet & Transaksi**, promotor memasukkan alamat publik wallet petugas dan menunjuknya.
5. Pembeli memakai wallet berbeda yang bukan promotor atau petugas, lalu membeli tiket `ON_SALE` di **Tiket Saya & Pembelian**.
6. Pemilik tiket dapat mengirimnya satu kali secara gratis ke wallet pribadi lain sebelum tanggal konser dan sebelum validasi.
7. Petugas gerbang menggunakan **Kelola Status** untuk memvalidasi, check-in, dan menandai tiket terpakai.

Setiap transaksi tulis memakai SepoliaETH untuk gas. Pembeli juga membayar harga tiket. Membuka dashboard, membaca detail, atau memeriksa data tidak mengirim transaksi. Petugas dan pembeli perlu saldo testnet di wallet masing-masing.

## Deploy Streamlit secara online

1. Push source project ke repositori GitHub.
2. Buat aplikasi di Streamlit Community Cloud dan pilih file `Tugas6/app.py`.
3. Di pengaturan aplikasi, buka **Secrets** dan masukkan:

   ```toml
   SEPOLIA_RPC_URL = "https://eth-sepolia.g.alchemy.com/v2/API_KEY_ANDA"
   CONTRACT_ADDRESS = "0xALAMAT_KONTRAK_SEPOLIA"
   WALLETCONNECT_PROJECT_ID = "PROJECT_ID_WALLETCONNECT_ANDA"
   ```

4. Simpan dan deploy/restart aplikasi.
5. Buka aplikasi di browser yang memiliki MetaMask atau dari browser HP biasa, pilih Sepolia, lalu sambungkan wallet.

> Streamlit Cloud memerlukan RPC Sepolia, alamat kontrak, dan Project ID WalletConnect untuk fallback mobile. **Jangan menaruh `DEPLOYER_PRIVATE_KEY` di Streamlit Secrets.** Wallet di browser menandatangani transaksi pengguna.

## Pengujian dan analisis

Jalankan unit test Hardhat:

```cmd
npx hardhat test
```

Perintah praktikum untuk analisis:

```cmd
slither .
slither . --print human-summary
slither . --severity-threshold high,medium
npx hardhat compile
```

SMTChecker dikonfigurasi melalui `modelChecker` di `hardhat.config.js`. Baca dan jelaskan hasil Slither, SMTChecker, serta perbandingannya dengan checklist audit; output alat bukan pengganti audit manual.

## Keamanan dan batasan

- Jangan commit `.env` atau `.streamlit/secrets.toml`. Simpan keduanya hanya di komputer lokal atau Secrets hosting.
- Jangan masukkan private key atau recovery phrase ke Streamlit, README, screenshot, atau GitHub.
- Endpoint RPC dapat mengandung API key. Simpan sebagai secret dan rotate key jika pernah terbagikan.
- `deployment.json` memuat informasi deployment publik, tetapi aplikasi online sebaiknya memakai `CONTRACT_ADDRESS` dari Streamlit Secrets.
- Penjualan ulang berbayar tidak tersedia. Transfer yang diizinkan hanya satu kali, gratis, dan dibatasi status, waktu, serta alamat penerima.
- Ini prototipe pendidikan di testnet, bukan sistem penjualan tiket produksi.

## Struktur proyek

```text
Tugas6/
├── app.py
├── contracts/
│   ├── ConcertTicketing.sol
│   └── ConcertTicketing.abi.json
├── scripts/deploy.js
├── test/ConcertTicketing.js
├── wallet_component/index.html
├── .streamlit/secrets.toml.example
├── hardhat.config.js
├── requirements.txt
└── package.json
```

## Pemecahan masalah

| Gejala | Yang perlu diperiksa |
|---|---|
| Aplikasi tidak tersambung ke RPC | Periksa `SEPOLIA_RPC_URL` di `.streamlit/secrets.toml` dan pastikan URL mengarah ke Sepolia. |
| Chain ID MetaMask `31337` | Itu jaringan Hardhat lokal. Pilih/configure Sepolia dengan Chain ID `11155111`, lalu sambungkan ulang wallet. |
| Tombol promotor tidak aktif | Sambungkan wallet deployer dan cocokkan dengan alamat **Promotor** di Dashboard. |
| Transaksi gagal karena saldo | Wallet pengirim perlu SepoliaETH untuk gas; pembeli juga perlu saldo untuk harga tiket. |
| ABI tidak ditemukan | Pastikan `contracts/ConcertTicketing.abi.json` ada di repositori. |
| Alamat kontrak tidak ditemukan di Sepolia | Periksa `CONTRACT_ADDRESS` dan pastikan berasal dari deployment jaringan Sepolia. |
| Wallet tidak muncul | Buka aplikasi di browser dengan MetaMask atau gunakan WalletConnect/QR untuk MetaMask Mobile. Periksa `WALLETCONNECT_PROJECT_ID`. |

---

<div align="center">

Dibuat oleh **Kelompok 5**: Much. Mentari Adriansyah, Bintang Mutiara Arsy, dan Muh. Hafizh Abdul Karim · Informatika UIN Siber Syekh Nurjati Cirebon

</div>

