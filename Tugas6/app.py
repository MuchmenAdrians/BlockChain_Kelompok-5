"""
ConcertChain - Aplikasi Tiket Konser Berbasis Blockchain
Smart contract : ConcertTicketing.sol (ERC-721 + status tiket + riwayat)
Framework      : Streamlit + Web3.py
Jalankan       : streamlit run app.py
"""

import base64
import html as _html
import json
import os
import re
import secrets
import time
from datetime import datetime
from decimal import Decimal, InvalidOperation
from io import BytesIO
from pathlib import Path

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
from streamlit.errors import StreamlitSecretNotFoundError
from web3 import Web3

try:
    import qrcode

    HAS_QR = True
except ImportError:  # QR bersifat opsional
    HAS_QR = False

st.set_page_config(page_title="ConcertChain", page_icon="🎫", layout="wide")

# =========================================
# KONFIGURASI
# =========================================

PROJECT_DIR = Path(__file__).parent
ABI_PATH = PROJECT_DIR / "contracts" / "ConcertTicketing.abi.json"
wallet_component = components.declare_component(
    "concertchain_wallet", path=str(PROJECT_DIR / "wallet_component")
)


def secret_or_env(name):
    try:
        return st.secrets.get(name, os.getenv(name, ""))
    except StreamlitSecretNotFoundError:
        return os.getenv(name, "")


RPC_URL = secret_or_env("SEPOLIA_RPC_URL")
CONTRACT_ADDRESS_SETTING = secret_or_env("CONTRACT_ADDRESS")
WALLETCONNECT_PROJECT_ID = secret_or_env("WALLETCONNECT_PROJECT_ID")
if not CONTRACT_ADDRESS_SETTING:
    deployment_path = PROJECT_DIR / "deployment.json"
    if deployment_path.exists():
        with open(deployment_path, "r", encoding="utf-8") as file:
            CONTRACT_ADDRESS_SETTING = json.load(file).get("address", "")

if not RPC_URL:
    st.error("SEPOLIA_RPC_URL belum diatur. Tambahkan di .streamlit/secrets.toml atau Streamlit Cloud Secrets.")
    st.stop()
if not CONTRACT_ADDRESS_SETTING:
    st.error("CONTRACT_ADDRESS belum diatur. Tambahkan alamat kontrak Sepolia di Streamlit Secrets.")
    st.stop()
if not ABI_PATH.exists():
    st.error("ABI kontrak tidak ditemukan di contracts/ConcertTicketing.abi.json.")
    st.stop()

CONTRACT_ADDRESS = Web3.to_checksum_address(CONTRACT_ADDRESS_SETTING)

# Urutan harus sama dengan enum Status di smart contract
STATUS = [
    ("CREATED", "Dibuat", "#64748b"),
    ("APPROVED", "Disetujui", "#0ea5e9"),
    ("ON_SALE", "Dijual", "#8b5cf6"),
    ("SOLD", "Terjual", "#f59e0b"),
    ("VALIDATED", "Divalidasi", "#14b8a6"),
    ("CHECKED_IN", "Check-in", "#22c55e"),
    ("USED", "Terpakai", "#ef4444"),
    ("CANCELLED", "Dibatalkan", "#64748b"),
]
GATE_FROM = 4  # status >= VALIDATED ditetapkan petugas gerbang

# =========================================
# GAYA TAMPILAN
# =========================================

st.markdown(
    """
<style>
.hero{background:linear-gradient(120deg,#6d28d9,#db2777 60%,#f59e0b);
  padding:26px 32px;border-radius:18px;color:#fff;margin-bottom:18px}
.hero h1{margin:0;font-size:2rem;color:#fff;padding:0}
.hero p{margin:4px 0 0;opacity:.92}
.badge{display:inline-block;padding:2px 11px;border-radius:999px;color:#fff;
  font-size:.75rem;font-weight:600;letter-spacing:.3px}
.stub{display:flex;border-radius:18px;overflow:hidden;color:#fff;
  background:linear-gradient(120deg,#4c1d95,#be185d);margin:6px 0 14px}
.stub-main{flex:3;padding:22px 26px}
.stub-side{flex:1;padding:22px 18px;border-left:3px dashed rgba(255,255,255,.55);
  display:flex;flex-direction:column;justify-content:center;align-items:center;
  background:rgba(0,0,0,.18);text-align:center}
.stub-label{font-size:.75rem;letter-spacing:2px;opacity:.8}
.stub-title{font-size:1.7rem;font-weight:800;margin:6px 0 4px}
.stub-id{font-size:2.2rem;font-weight:800}
.verify{padding:26px;border-radius:16px;text-align:center;color:#fff;
  font-size:1.6rem;font-weight:800;margin:10px 0}
.mono{font-family:monospace;font-size:.85rem;word-break:break-all}
</style>
""",
    unsafe_allow_html=True,
)

# =========================================
# KONEKSI WEB3.PY
# =========================================

w3 = Web3(Web3.HTTPProvider(RPC_URL, request_kwargs={"timeout": 15}))

# =========================================
# CEK KONEKSI BLOCKCHAIN
# =========================================

if not w3.is_connected():
    st.error("Tidak dapat terhubung ke Sepolia. Periksa SEPOLIA_RPC_URL di Secrets.")
    st.stop()
if w3.eth.chain_id != 11155111:
    st.error(f"RPC mengarah ke chain ID {w3.eth.chain_id}, bukan Sepolia (11155111).")
    st.stop()

# =========================================
# LOAD CONTRACT ABI
# =========================================

with open(ABI_PATH, "r", encoding="utf-8-sig") as file:
    CONTRACT_ABI = json.load(file)

# =========================================
# INISIALISASI SMART CONTRACT
# =========================================

ticket_contract = w3.eth.contract(address=CONTRACT_ADDRESS, abi=CONTRACT_ABI)

if len(w3.eth.get_code(CONTRACT_ADDRESS)) == 0:
    st.error("Tidak ditemukan smart contract di alamat tersebut pada Sepolia. Periksa CONTRACT_ADDRESS.")
    st.stop()

# =========================================
# FUNGSI BANTU
# =========================================

if "tx_log" not in st.session_state:
    st.session_state.tx_log = []
if "flash" not in st.session_state:
    st.session_state.flash = None


def esc(x):
    return _html.escape(str(x))


def short(addr):
    return f"{addr[:6]}…{addr[-4:]}"


def fmt_ts(ts):
    return datetime.fromtimestamp(ts).strftime("%d %b %Y %H:%M")


def badge(status):
    name, label, color = STATUS[status]
    return f'<span class="badge" style="background:{color}">{name}</span>'


def _get(obj, idx, key):
    """Struct dari web3 bisa berupa tuple atau dict; tangani keduanya."""
    return obj[key] if hasattr(obj, "keys") else obj[idx]


def parse_ticket(raw):
    t, owner, uri = raw
    price_wei = _get(t, 3, "price")
    return {
        "id": _get(t, 0, "id"),
        "event": _get(t, 1, "eventName"),
        "category": _get(t, 2, "category"),
        "price_wei": price_wei,
        "price": float(Web3.from_wei(price_wei, "ether")),
        "quota": _get(t, 4, "quota"),
        "date": _get(t, 5, "date"),
        "status": int(_get(t, 6, "status")),
        "updated": _get(t, 7, "timestamp"),
        "transferred_once": bool(_get(t, 8, "transferredOnce")) if len(t) > 8 else False,
        "owner": owner,
        "uri": uri,
    }


def load_tickets():
    """Ambil semua tiket langsung dari smart contract."""
    total = ticket_contract.functions.totalTickets().call()
    return [
        parse_ticket(ticket_contract.functions.getTicket(i).call())
        for i in range(1, total + 1)
    ]


def ticket_df(tickets):
    return pd.DataFrame(
        [
            {
                "ID": t["id"],
                "Event": t["event"],
                "Kategori": t["category"],
                "Harga (ETH)": t["price"],
                "Kuota": t["quota"],
                "Tanggal": fmt_ts(t["date"]),
                "Status": STATUS[t["status"]][0],
                "Pemilik": t["owner"],
            }
            for t in tickets
        ]
    )


def revert_reason(exc):
    text = str(exc)
    for pat in (
        r"reverted with reason string '([^']*)'",
        r"execution reverted: ([^\"'\n]*)",
        r"revert(?:ed)?:? ([^\"'\n]*)",
    ):
        m = re.search(pat, text)
        if m and m.group(1).strip():
            return m.group(1).strip()
    return text[:200]


def log_tx(action, tx_hash, status, detail=""):
    st.session_state.tx_log.insert(
        0,
        {
            "Waktu": datetime.now().strftime("%H:%M:%S"),
            "Aksi": action,
            "Status": status,
            "Tx Hash": tx_hash,
            "Detail": detail,
        },
    )


def send_tx(label, fn, sender, value=0):
    """Simulasikan transaksi, minta wallet menandatanganinya, lalu tunggu receipt."""
    if not st.session_state.get("wallet_address"):
        st.error("Sambungkan wallet terlebih dahulu.")
        return None
    if sender.lower() != st.session_state.wallet_address.lower():
        st.error("Wallet berubah. Sambungkan wallet yang akan mengirim transaksi.")
        return None

    try:
        tx_params = {"from": sender, "value": value}
        fn.call(tx_params)
    except Exception as exc:
        reason = revert_reason(exc)
        log_tx(label, "-", "❌ Ditolak", reason)
        st.error(f"❌ Transaksi ditolak kontrak: {reason}")
        return None

    tx_data = fn._encode_transaction_data()
    fingerprint = f"{sender.lower()}:{ticket_contract.address.lower()}:{tx_data}:{value}:{label}"
    pending = st.session_state.get("pending_wallet_tx")
    if not pending or pending["fingerprint"] != fingerprint:
        pending = {"fingerprint": fingerprint, "request_id": secrets.token_hex(12)}
        st.session_state.pending_wallet_tx = pending

    result = wallet_component(
        action="send",
        request_id=pending["request_id"],
        walletconnect_project_id=WALLETCONNECT_PROJECT_ID,
        transaction={
            "from": Web3.to_checksum_address(sender),
            "to": ticket_contract.address,
            "data": tx_data,
            "value": hex(value),
        },
        key=f"wallet_tx_{pending['request_id']}",
        default=None,
    )
    if result is None:
        st.info("Klik tombol wallet di bawah, lalu periksa dan setujui transaksi di wallet.")
        return None
    if not result.get("ok"):
        st.session_state.pop("pending_wallet_tx", None)
        detail = result.get("error", "Transaksi tidak disetujui di wallet.")
        log_tx(label, "-", "❌ Ditolak", detail[:150])
        st.error(f"Transaksi tidak dikirim: {detail}")
        return None

    tx_hash = result["tx_hash"]
    try:
        with st.spinner("⏳ Menunggu konfirmasi transaksi..."):
            receipt = w3.eth.wait_for_transaction_receipt(tx_hash, timeout=180)
    except Exception as exc:
        log_tx(label, "-", "❌ Gagal", str(exc)[:150])
        st.error(f"❌ Transaksi gagal: {str(exc)[:200]}")
        st.session_state.pop("pending_wallet_tx", None)
        return None
    st.session_state.pop("pending_wallet_tx", None)

    h = tx_hash.hex() if hasattr(tx_hash, "hex") else str(tx_hash)
    h = h if h.startswith("0x") else "0x" + h
    if receipt["status"] == 1:
        log_tx(label, h, "✅ Berhasil", f"Blok {receipt['blockNumber']}")
        st.session_state.flash = (
            "success",
            f"✅ {label} berhasil (blok {receipt['blockNumber']}, "
            f"gas {receipt['gasUsed']}). Tx: {h}",
        )
        return receipt
    log_tx(label, h, "❌ Gagal", "status 0")
    st.error("❌ Transaksi gagal dieksekusi (status 0).")
    return None


def make_qr(text):
    if not HAS_QR:
        return None
    buf = BytesIO()
    qrcode.make(text).save(buf, format="PNG")
    return buf.getvalue()


def header(title, subtitle):
    st.markdown(
        f'<div class="hero"><h1>{esc(title)}</h1><p>{esc(subtitle)}</p></div>',
        unsafe_allow_html=True,
    )


# =========================================
# SIDEBAR: NAVIGASI + WALLET AKTIF
# =========================================

P_DASH = "🏠 Dashboard"
P_LIST = "🎪 Daftar Tiket"
P_CREATE = "➕ Terbitkan Tiket"
P_DETAIL = "🔎 Detail Tiket"
P_MINE = "🎟️ Tiket Saya & Transfer"
P_STATUS = "🔄 Kelola Status"
P_VERIFY = "✅ Verifikasi Tiket"
P_WALLET = "👛 Wallet & Transaksi"
PAGES = [P_DASH, P_LIST, P_CREATE, P_DETAIL, P_MINE, P_STATUS, P_VERIFY, P_WALLET]

promoter_addr = ticket_contract.functions.promoter().call()
if "wallet_address" not in st.session_state:
    st.session_state.wallet_address = None
if "wallet_connection_error" not in st.session_state:
    st.session_state.wallet_connection_error = None


def role_of(addr):
    if addr.lower() == promoter_addr.lower():
        return "Promotor"
    if ticket_contract.functions.isGate(addr).call():
        return "Petugas Gerbang"
    return "Pengunjung"


with st.sidebar:
    st.markdown("## 🎫 ConcertChain")
    st.caption("Tiket konser NFT di atas blockchain")
    st.radio("Navigasi", PAGES, key="nav")
    st.divider()
    connect_result = wallet_component(
        action="idle",
        walletconnect_project_id=WALLETCONNECT_PROJECT_ID,
        key="wallet_connection",
        default=None,
    )
    if connect_result and connect_result.get("ok") and connect_result.get("address"):
        try:
            reported_chain = connect_result.get("chainId", "unknown")
            if isinstance(reported_chain, int):
                chain_id = reported_chain
            else:
                chain_text = str(reported_chain)
                chain_id = int(
                    chain_text, 16 if chain_text.lower().startswith("0x") else 10
                )
            if chain_id != 11155111:
                st.session_state.wallet_address = None
                st.session_state.wallet_connection_error = (
                    f"Wallet melaporkan chain ID {chain_id}; pilih Sepolia (11155111). "
                    f"Wallet yang terdeteksi: {connect_result['address']}"
                )
            else:
                st.session_state.wallet_address = Web3.to_checksum_address(connect_result["address"])
                st.session_state.wallet_connection_error = None
        except (TypeError, ValueError):
            st.session_state.wallet_address = None
            st.session_state.wallet_connection_error = (
                f"Informasi jaringan wallet tidak terbaca. Wallet yang terdeteksi: "
                f"{connect_result.get('address', 'tidak diketahui')}"
            )
    if st.session_state.wallet_connection_error:
        st.error(st.session_state.wallet_connection_error)

    active = st.session_state.wallet_address or "0x0000000000000000000000000000000000000000"
    active_role = role_of(active) if st.session_state.wallet_address else "Belum terhubung"
    accounts = [active] if st.session_state.wallet_address else []
    if st.session_state.wallet_address:
        st.caption(f"Wallet: `{active}`")
        st.caption(f"Peran: **{active_role}**")
        st.caption(f"Saldo: {float(Web3.from_wei(w3.eth.get_balance(active), 'ether')):.4f} Sepolia ETH")
    else:
        st.caption("Hubungkan wallet untuk membeli tiket atau mengelola tiket.")
    st.divider()
    st.success(f"🟢 Sepolia · blok {w3.eth.block_number}")


def goto_detail(ticket_id):
    st.session_state["detail_id"] = ticket_id
    st.session_state["nav"] = P_DETAIL


# =========================================
# HALAMAN 1: DASHBOARD
# =========================================


def page_dashboard():
    header("ConcertChain", "Penerbitan, kepemilikan, dan validasi tiket konser yang transparan.")
    tickets = load_tickets()

    c = st.columns(4)
    c[0].metric("Total Tiket", len(tickets))
    c[1].metric("Jumlah Event", len({t["event"] for t in tickets}))
    c[2].metric("Tiket Terjual", sum(1 for t in tickets if t["status"] >= 3))
    c[3].metric("Check-in / Terpakai", sum(1 for t in tickets if t["status"] >= 5))

    st.subheader("Status Koneksi Blockchain")
    a, b = st.columns(2)
    with a:
        st.markdown(
            f"- **Status:** 🟢 Terhubung\n"
            f"- **Chain ID:** {w3.eth.chain_id}\n"
            f"- **Blok terakhir:** {w3.eth.block_number}\n"
            "- **RPC:** Sepolia (URL disimpan di Secrets)"
        )
    with b:
        st.markdown(
            f"- **Kontrak:** {ticket_contract.functions.name().call()} "
            f"({ticket_contract.functions.symbol().call()})\n"
            f"- **Alamat:** <span class='mono'>{CONTRACT_ADDRESS}</span>\n"
            f"- **Promotor:** <span class='mono'>{promoter_addr}</span>",
            unsafe_allow_html=True,
        )

    st.subheader("Alur Status Tiket")
    cols = st.columns(len(STATUS))
    counts = []
    for i, (name, label, _) in enumerate(STATUS):
        n = sum(1 for t in tickets if t["status"] == i)
        counts.append(n)
        cols[i].metric(label, n)
    st.caption("CREATED → APPROVED → ON_SALE → SOLD (promotor) → VALIDATED → CHECKED_IN → USED (petugas gerbang)")

    if tickets:
        st.bar_chart(pd.DataFrame({"Jumlah tiket": counts}, index=[s[1] for s in STATUS]))
        st.subheader("Tiket Terbaru")
        st.dataframe(ticket_df(tickets[-5:][::-1]), hide_index=True)
    else:
        st.info("Belum ada tiket. Promotor dapat menerbitkan tiket di menu **Terbitkan Tiket**.")


# =========================================
# HALAMAN 2: DAFTAR TIKET (DATA MANAGEMENT)
# =========================================


def page_list():
    header("Daftar Tiket", "Seluruh data dibaca langsung dari smart contract.")
    tickets = load_tickets()
    if not tickets:
        st.info("Belum ada tiket yang diterbitkan.")
        return

    f1, f2, f3 = st.columns([2, 1, 2])
    q = f1.text_input("Cari event", placeholder="Nama event...")
    cats = sorted({t["category"] for t in tickets})
    cat = f2.selectbox("Kategori", ["Semua"] + cats)
    stat = f3.multiselect("Status", [s[0] for s in STATUS])

    shown = [
        t
        for t in tickets
        if (not q or q.lower() in t["event"].lower())
        and (cat == "Semua" or t["category"] == cat)
        and (not stat or STATUS[t["status"]][0] in stat)
    ]
    st.caption(f"Menampilkan {len(shown)} dari {len(tickets)} tiket")

    tab_card, tab_table = st.tabs(["🎴 Kartu", "📋 Tabel"])
    with tab_card:
        cols = st.columns(3)
        for i, t in enumerate(shown):
            with cols[i % 3].container(border=True):
                st.markdown(
                    f"**#{t['id']} · {esc(t['event'])}**<br>"
                    f"{esc(t['category'])} · {fmt_ts(t['date'])}<br>"
                    f"💰 {t['price']:g} ETH · 👥 kuota {t['quota']}<br>"
                    f"{badge(t['status'])}",
                    unsafe_allow_html=True,
                )
                st.caption(f"Pemilik: {short(t['owner'])}")
                st.button("Lihat Detail", key=f"d{t['id']}", on_click=goto_detail, args=(t["id"],))
    with tab_table:
        st.dataframe(ticket_df(shown), hide_index=True)


# =========================================
# HALAMAN 3: TERBITKAN TIKET (FORM INPUT)
# =========================================


def page_create():
    header("Terbitkan Tiket", "Hanya promotor yang dapat membuat tiket baru.")
    is_promoter = active.lower() == promoter_addr.lower()
    if not is_promoter:
        st.warning("Wallet aktif bukan promotor. Sambungkan wallet promotor untuk menerbitkan tiket.")

    with st.form("create_form"):
        c1, c2 = st.columns(2)
        event_name = c1.text_input("Nama event", placeholder="Contoh: Konser Tulus Jakarta")
        cat_choice = c2.selectbox("Kategori tiket", ["Regular", "VIP", "VVIP", "Festival", "Early Bird", "Lainnya"])
        cat_other = c2.text_input("Kategori lain (jika memilih Lainnya)")

        c3, c4 = st.columns(2)
        price = c3.number_input("Harga (ETH)", min_value=0.0, value=0.05, step=0.01, format="%.4f")
        quota = c4.number_input("Kuota total event/kategori/harga", min_value=1, value=100, step=1)
        st.caption("Satu kali penerbitan membuat satu NFT. Ulangi penerbitan dengan kombinasi event, kategori, harga, dan tanggal yang sama sampai kuota tercapai.")

        c5, c6 = st.columns(2)
        d = c5.date_input("Tanggal konser", min_value=datetime.now().date())
        tm = c6.time_input("Jam mulai", value=datetime.strptime("19:00", "%H:%M").time())

        st.markdown("**Metadata NFT**")
        auto = st.checkbox("Buat metadata otomatis", value=True)
        venue = st.text_input("Lokasi / venue", placeholder="Contoh: Istora Senayan")
        desc = st.text_area("Deskripsi", placeholder="Deskripsi singkat event", height=80)
        manual_uri = st.text_input("URI metadata manual (ipfs:// atau https://)", disabled=auto)

        submit = st.form_submit_button("🎫 Terbitkan Tiket", disabled=not is_promoter)

    if not submit:
        return

    category = cat_other.strip() if cat_choice == "Lainnya" else cat_choice
    errors = []
    if len(event_name.strip()) < 3:
        errors.append("Nama event minimal 3 karakter.")
    if len(event_name.strip()) > 100:
        errors.append("Nama event maksimal 100 karakter.")
    if not category:
        errors.append("Kategori tidak boleh kosong.")
    if price <= 0:
        errors.append("Harga harus lebih dari 0.")
    if quota <= 0:
        errors.append("Kuota harus lebih dari 0.")

    ts = int(datetime.combine(d, tm).timestamp())
    if ts <= w3.eth.get_block("latest")["timestamp"]:
        errors.append("Tanggal dan jam konser harus di masa depan.")

    if auto:
        if not venue.strip():
            errors.append("Lokasi wajib diisi untuk metadata otomatis.")
        meta = {
            "name": f"{event_name.strip()} - {category}",
            "description": desc.strip(),
            "attributes": [
                {"trait_type": "Venue", "value": venue.strip()},
                {"trait_type": "Category", "value": category},
            ],
        }
        uri = "data:application/json;base64," + base64.b64encode(
            json.dumps(meta).encode()
        ).decode()
    else:
        uri = manual_uri.strip()
        if not re.match(r"^(ipfs|https?)://\S+$", uri):
            errors.append("URI metadata harus diawali ipfs://, http://, atau https://.")

    if errors:
        for e in errors:
            st.error(e)
        return

    try:
        price_wei = Web3.to_wei(Decimal(str(price)), "ether")
    except InvalidOperation:
        st.error("Harga tidak valid.")
        return

    fn = ticket_contract.functions.createTicket(
        event_name.strip(), category, price_wei, int(quota), ts, uri
    )
    if send_tx("Terbitkan tiket", fn, active):
        st.rerun()


# =========================================
# HALAMAN 4: DETAIL TIKET
# =========================================


def page_detail():
    header("Detail Tiket", "Informasi lengkap, QR Code, dan riwayat tiket dari blockchain.")
    total = ticket_contract.functions.totalTickets().call()
    if total == 0:
        st.info("Belum ada tiket.")
        return

    ids = list(range(1, total + 1))
    if st.session_state.get("detail_id") not in ids:
        st.session_state["detail_id"] = ids[0]
    tid = st.selectbox("Pilih ID tiket", ids, key="detail_id")

    t = parse_ticket(ticket_contract.functions.getTicket(tid).call())
    st.markdown(
        f"""
<div class="stub">
  <div class="stub-main">
    <div class="stub-label">CONCERT TICKET</div>
    <div class="stub-title">{esc(t['event'])}</div>
    <div>{esc(t['category'])} · {fmt_ts(t['date'])}</div>
    <div style="margin-top:10px">{badge(t['status'])}</div>
  </div>
  <div class="stub-side">
    <div class="stub-label">TIKET</div>
    <div class="stub-id">#{t['id']}</div>
    <div>{t['price']:g} ETH</div>
  </div>
</div>""",
        unsafe_allow_html=True,
    )
    st.progress(t["status"] / (len(STATUS) - 1), text=f"Tahap {t['status'] + 1} dari {len(STATUS)}: {STATUS[t['status']][1]}")

    a, b = st.columns([2, 1])
    with a:
        st.markdown(
            f"- **Pemilik saat ini:** <span class='mono'>{t['owner']}</span>\n"
            f"- **Promotor (penerbit):** <span class='mono'>{promoter_addr}</span>\n"
            f"- **Kuota:** {t['quota']}\n"
            f"- **Terakhir diperbarui:** {fmt_ts(t['updated'])}",
            unsafe_allow_html=True,
        )
        if t["uri"].startswith("data:application/json;base64,"):
            with st.expander("Metadata NFT"):
                try:
                    st.json(json.loads(base64.b64decode(t["uri"].split(",", 1)[1])))
                except Exception:
                    st.code(t["uri"])
        else:
            st.markdown(f"**Metadata URI:** `{t['uri']}`")
    with b:
        png = make_qr(f"CTIX|{CONTRACT_ADDRESS}|{t['id']}")
        if png:
            st.image(png, caption="QR Code tiket", width=190)
        else:
            st.info("Pasang `qrcode[pil]` untuk menampilkan QR Code.")

    st.subheader("Riwayat Tiket (terbaru → terlama)")
    hist = ticket_contract.functions.getHistory(tid).call()
    rows = [
        {
            "Waktu": fmt_ts(_get(h, 4, "timestamp")),
            "Aksi": _get(h, 0, "action"),
            "Pelaku": _get(h, 1, "actor"),
            "Pemilik": _get(h, 2, "owner"),
            "Status": STATUS[int(_get(h, 3, "status"))][0],
        }
        for h in hist
    ]
    st.dataframe(pd.DataFrame(rows), hide_index=True)


# =========================================
# HALAMAN 5: TIKET SAYA & TRANSFER
# =========================================


def page_mine():
    header("Tiket Saya & Pembelian", "Beli tiket yang sedang dijual atau lihat tiket milik wallet aktif.")
    tickets = load_tickets()
    mine = [t for t in tickets if t["owner"].lower() == active.lower()]
    st.markdown(f"Wallet aktif: <span class='mono'>{active}</span>", unsafe_allow_html=True)
    st.subheader("Tiket yang sedang dijual")
    chain_now = w3.eth.get_block("latest")["timestamp"]
    on_sale = [t for t in tickets if t["status"] == 2 and t["date"] > chain_now]
    if on_sale:
        st.dataframe(ticket_df(on_sale), hide_index=True)
        if active.lower() == promoter_addr.lower():
            st.info("Promotor tidak dapat membeli tiketnya sendiri. Pilih wallet pembeli di sidebar.")
        elif active_role == "Petugas Gerbang":
            st.info("Wallet petugas gerbang tidak dapat membeli tiket. Pilih wallet pribadi yang tidak ditunjuk sebagai petugas.")
        else:
            tid = st.selectbox(
                "Pilih tiket",
                [t["id"] for t in on_sale],
                format_func=lambda i: f"#{i} · {next(t['event'] for t in on_sale if t['id'] == i)} · {next(t['price'] for t in on_sale if t['id'] == i):g} ETH",
            )
            chosen = next(t for t in on_sale if t["id"] == tid)
            st.caption(f"Pembayaran tepat {chosen['price']:g} ETH akan ditahan kontrak sampai tanggal konser.")
            confirm = st.checkbox("Konfirmasi pembelian; pembayaran tidak dapat dibatalkan setelah transaksi berhasil")
            if st.button("Beli Tiket", disabled=not confirm):
                fn = ticket_contract.functions.purchaseTicket(tid)
                if send_tx(f"Pembelian tiket #{tid}", fn, active, value=chosen["price_wei"]):
                    st.rerun()
    else:
        st.info("Belum ada tiket berstatus ON_SALE.")

    st.subheader("Tiket milik saya")
    if mine:
        st.dataframe(ticket_df(mine).drop(columns=["Pemilik"]), hide_index=True)
    else:
        st.info("Wallet ini belum memiliki tiket.")

    transfer_candidates = [
        t for t in mine
        if t["status"] == 3
        and t["date"] > chain_now
        and not ticket_contract.functions.giftTransferUsed(t["id"]).call()
    ]
    if transfer_candidates:
        st.subheader("Kirim tiket ke orang lain")
        st.caption("Satu kali transfer gratis per tiket ke wallet pribadi yang bukan promotor atau petugas gerbang. Transfer hanya berlaku sebelum validasi dan tanggal konser.")
        transfer_id = st.selectbox(
            "Pilih tiket untuk dikirim",
            [t["id"] for t in transfer_candidates],
            format_func=lambda i: f"#{i} · {next(t['event'] for t in transfer_candidates if t['id'] == i)}",
            key="gift_transfer_ticket_id",
        )
        recipient_options = ["Ketik alamat manual"] + [
            f"#{i} · {account}"
            for i, account in enumerate(accounts)
            if account.lower() != active.lower()
            and account.lower() != promoter_addr.lower()
            and not ticket_contract.functions.isGate(account).call()
        ]
        recipient_choice = st.selectbox("Penerima", recipient_options, key="gift_transfer_recipient")
        if recipient_choice == "Ketik alamat manual":
            recipient_value = st.text_input("Alamat wallet penerima", key="gift_transfer_address")
        else:
            recipient_value = recipient_choice.split(" · ", 1)[1]
            st.caption(f"Alamat penerima: `{recipient_value}`")
        transfer_confirm = st.checkbox("Saya yakin mengirim tiket ini; jatah transfer satu kali akan digunakan", key="gift_transfer_confirm")
        if st.button("Kirim Tiket", disabled=not transfer_confirm):
            if not Web3.is_address(recipient_value):
                st.error("Alamat wallet penerima tidak valid.")
            elif recipient_value.lower() == active.lower():
                st.error("Penerima harus berbeda dari wallet aktif.")
            elif recipient_value.lower() == promoter_addr.lower() or ticket_contract.functions.isGate(Web3.to_checksum_address(recipient_value)).call():
                st.error("Penerima harus wallet pribadi, bukan wallet promotor atau petugas gerbang.")
            else:
                fn = ticket_contract.functions.transferTicket(transfer_id, Web3.to_checksum_address(recipient_value))
                if send_tx(f"Kirim tiket #{transfer_id}", fn, active):
                    st.rerun()

    refund_candidates = [
        t for t in mine
        if t["status"] == 7
        and t["transferred_once"]
        and not ticket_contract.functions.refunded(t["id"]).call()
    ]
    if refund_candidates:
        st.subheader("Refund tiket dibatalkan")
        refund_id = st.selectbox(
            "Pilih tiket untuk refund",
            [t["id"] for t in refund_candidates],
            key="refund_ticket_id",
        )
        refund_ticket = next(t for t in refund_candidates if t["id"] == refund_id)
        st.caption(f"Refund penuh: {refund_ticket['price']:g} ETH ke wallet aktif.")
        if st.button("Ambil Refund"):
            if send_tx(
                f"Refund tiket #{refund_id}",
                ticket_contract.functions.refundTicket(refund_id),
                active,
            ):
                st.rerun()


# =========================================
# HALAMAN 6: KELOLA STATUS
# =========================================


def page_status():
    header("Kelola Status Tiket", "Status maju satu tahap, oleh pihak yang berwenang.")
    tickets = load_tickets()
    if not tickets:
        st.info("Belum ada tiket.")
        return

    st.markdown(
        "| Tahap | Pihak berwenang |\n|---|---|\n"
        "| APPROVED, ON_SALE, SOLD | Promotor |\n"
        "| VALIDATED, CHECKED_IN, USED | Petugas gerbang |"
    )
    tid = st.selectbox(
        "Pilih tiket",
        [t["id"] for t in tickets],
        format_func=lambda i: f"#{i} · {tickets[i - 1]['event']} ({STATUS[tickets[i - 1]['status']][0]})",
    )
    t = tickets[tid - 1]
    st.markdown(f"Status saat ini: {badge(t['status'])}", unsafe_allow_html=True)

    if t["status"] == 7:
        st.info("Tiket dibatalkan. Pemilik dapat mengambil refund di menu Tiket Saya & Pembelian.")
        return

    if active.lower() == promoter_addr.lower() and t["status"] < 5 and t["date"] > w3.eth.get_block("latest")["timestamp"]:
        if st.button(f"Batalkan tiket #{tid} dan izinkan refund"):
            if send_tx(f"Batalkan tiket #{tid}", ticket_contract.functions.cancelTicket(tid), active):
                st.rerun()

    if (
        ticket_contract.functions.paymentRecipient(tid).call().lower() == active.lower()
        and t["transferred_once"]
        and t["status"] != 7
        and t["date"] <= w3.eth.get_block("latest")["timestamp"]
        and not ticket_contract.functions.paymentClaimed(tid).call()
    ):
        st.caption("Hasil penjualan dapat diambil setelah tanggal konser.")
        if st.button(f"Ambil pembayaran tiket #{tid}"):
            if send_tx(f"Ambil pembayaran tiket #{tid}", ticket_contract.functions.claimPayment(tid), active):
                st.rerun()

    if t["status"] == 2:
        st.info("Status SOLD ditetapkan otomatis setelah pembeli membayar melalui menu Tiket Saya & Pembelian.")
        return

    if t["status"] == 6:
        st.info("Tiket sudah USED. Status akhir, tidak dapat diubah lagi.")
        return

    nxt = t["status"] + 1
    needed = "Petugas Gerbang" if nxt >= GATE_FROM else "Promotor"
    st.markdown(f"Tahap berikutnya: {badge(nxt)} · wajib ditetapkan oleh **{needed}**", unsafe_allow_html=True)
    if active_role != needed:
        st.warning(f"Wallet aktif berperan **{active_role}**. Sambungkan wallet {needed}.")

    if st.button(f"➡️ Ubah ke {STATUS[nxt][0]}", disabled=active_role != needed):
        if send_tx(f"Status tiket #{tid} → {STATUS[nxt][0]}", ticket_contract.functions.updateStatus(tid, nxt), active):
            st.rerun()


# =========================================
# HALAMAN 7: VERIFIKASI TIKET
# =========================================


def page_verify():
    header("Verifikasi Tiket", "Untuk petugas gerbang: cek keabsahan tiket dari ID atau QR Code.")
    c1, c2 = st.columns(2)
    tid = c1.number_input("ID tiket", min_value=1, value=1, step=1)
    wallet = c2.text_input("Wallet pemegang tiket (opsional)")

    if not st.button("🔍 Verifikasi"):
        return

    total = ticket_contract.functions.totalTickets().call()
    if tid > total:
        verdict, color, note = "INVALID", "#ef4444", "Tiket tidak terdaftar di smart contract."
        t = None
    else:
        t = parse_ticket(ticket_contract.functions.getTicket(int(tid)).call())
        if t["status"] == 7:
            verdict, color, note = "DIBATALKAN", "#64748b", "Tiket dibatalkan; pemilik dapat mengambil refund penuh."
        elif t["status"] == 6:
            verdict, color, note = "SUDAH DIPAKAI", "#f59e0b", "Tiket sudah berstatus USED."
        elif t["status"] >= 3:
            verdict, color, note = "VALID", "#22c55e", "Tiket sah dan belum dipakai."
        else:
            verdict, color, note = "BELUM VALID", "#64748b", "Tiket belum terjual (belum berstatus SOLD)."

    st.markdown(f'<div class="verify" style="background:{color}">{verdict}</div>', unsafe_allow_html=True)
    st.write(note)
    if t:
        st.markdown(
            f"**{esc(t['event'])}** · {esc(t['category'])} · {fmt_ts(t['date'])}<br>"
            f"Status: {badge(t['status'])}<br>"
            f"Pemilik: <span class='mono'>{t['owner']}</span>",
            unsafe_allow_html=True,
        )
        if wallet.strip():
            if not Web3.is_address(wallet.strip()):
                st.error("Alamat wallet tidak valid.")
            elif wallet.strip().lower() == t["owner"].lower():
                st.success("✅ Wallet cocok dengan pemilik tiket.")
            else:
                st.error("❌ Wallet BUKAN pemilik tiket ini.")


# =========================================
# HALAMAN 8: WALLET & TRANSAKSI
# =========================================


def page_wallet():
    header("Wallet & Transaksi", "Alamat wallet, peran, saldo, dan status transaksi.")
    st.markdown(f"**Wallet aktif:** <span class='mono'>{active}</span>", unsafe_allow_html=True)
    c = st.columns(3)
    c[0].metric("Peran", active_role)
    c[1].metric("Saldo (ETH)", f"{float(Web3.from_wei(w3.eth.get_balance(active), 'ether')):.4f}")
    c[2].metric("Jumlah transaksi (nonce)", w3.eth.get_transaction_count(active))

    st.subheader("Wallet tersambung")
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "#": i,
                    "Alamat": a,
                    "Peran": role_of(a),
                    "Saldo (ETH)": round(float(Web3.from_wei(w3.eth.get_balance(a), "ether")), 4),
                }
                for i, a in enumerate(accounts)
            ]
        ),
        hide_index=True,
    )

    st.subheader("Status Transaksi (sesi ini)")
    if st.session_state.tx_log:
        st.dataframe(pd.DataFrame(st.session_state.tx_log), hide_index=True)
    else:
        st.info("Belum ada transaksi pada sesi ini.")

    st.subheader("Administrasi Petugas Gerbang")
    st.caption("Hanya promotor yang dapat menunjuk atau mencabut petugas gerbang.")
    target = st.text_input("Alamat wallet petugas", key="gate_target")
    allow = st.radio("Tindakan", ["Tunjuk sebagai petugas gerbang", "Cabut akses"], horizontal=True)
    if st.button("Simpan perubahan", disabled=active_role != "Promotor"):
        if not Web3.is_address(target):
            st.error("Masukkan alamat wallet yang valid.")
        else:
            fn = ticket_contract.functions.setGate(
                Web3.to_checksum_address(target), allow.startswith("Tunjuk")
            )
            if send_tx("Atur petugas gerbang", fn, active):
                st.rerun()


# =========================================
# ROUTER
# =========================================

if st.session_state.flash:
    kind, msg = st.session_state.flash
    st.session_state.flash = None
    st.success(msg)

{
    P_DASH: page_dashboard,
    P_LIST: page_list,
    P_CREATE: page_create,
    P_DETAIL: page_detail,
    P_MINE: page_mine,
    P_STATUS: page_status,
    P_VERIFY: page_verify,
    P_WALLET: page_wallet,
}[st.session_state["nav"]]()
