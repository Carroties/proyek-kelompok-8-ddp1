"""Algoritma dana: estimasi, pembayaran, poin, push, dan refund.

Python murni (tanpa Django). 1 poin = Rp1. Semua angka bilangan bulat.
"""
from dataclasses import dataclass

DETIK = {"pilihan": 10, "skala": 8, "grid": 8, "singkat": 20, "esai": 60}

# harga per responden, porsi push (%), porsi kas (%), pilihan target
PAKET = {
    "1-5":  {"harga": 500,  "push": 10, "kas": 20, "target": (100, 200, 300)},
    "6-10": {"harga": 1000, "push": 15, "kas": 15, "target": (50, 100, 200, 300)},
    ">10":  {"harga": 1500, "push": 20, "kas": 10, "target": (50, 100, 200)},
}
PERSEN_DASAR = 70
BONUS_MINIMUM = 150


@dataclass
class Kas:
    saldo: int = 100_000   # modal awal
    terkunci: int = 0      # sudah dijanjikan untuk bonus survei lain

    @property
    def tersedia(self):
        return self.saldo - self.terkunci


@dataclass
class Dana:
    """Keuangan satu survei. Simpan semua field ini di database."""
    estimasi: str
    target: int
    harga: int
    poin_dasar: int
    dana_push: int
    porsi_kas: int
    terisi: int = 0
    total_poin: int = 0
    bonus: int = 0
    kas_dikunci: int = 0
    push_aktif: bool = False
    selesai: bool = False


def estimasi_waktu(jumlah_soal):
    """Contoh input: {"pilihan": 15, "skala": 20, "esai": 2}"""
    if any(n < 0 for n in jumlah_soal.values()):
        raise ValueError("Jumlah soal tidak boleh negatif")
    detik = sum(DETIK[jenis] * n for jenis, n in jumlah_soal.items())
    if detik == 0:
        raise ValueError("Survei harus punya pertanyaan")
    if detik <= 300:
        return "1-5"
    return "6-10" if detik <= 600 else ">10"


def bayar_paket(estimasi, target, kas):
    """Dipanggil sekali saat peneliti membayar."""
    paket = PAKET[estimasi]
    if target not in paket["target"]:
        raise ValueError(f"Target untuk {estimasi} menit: {paket['target']}")
    harga = paket["harga"] * target
    porsi_kas = harga * paket["kas"] // 100
    kas.saldo += porsi_kas
    return Dana(
        estimasi=estimasi,
        target=target,
        harga=harga,
        poin_dasar=paket["harga"] * PERSEN_DASAR // 100,
        dana_push=harga * paket["push"] // 100,
        porsi_kas=porsi_kas,
    )


def mulai_push(dana, kas):
    """Dipanggil saat H-3. Bonus hanya dihitung sekali."""
    sisa = dana.target - dana.terisi
    if dana.selesai or dana.push_aktif or sisa <= 0:
        return dana.bonus
    bagi = dana.dana_push // sisa
    bonus = min(max(bagi, BONUS_MINIMUM), dana.poin_dasar)
    kurang = max(0, bonus * sisa - dana.dana_push)
    if kurang > kas.tersedia:
        bonus, kurang = min(bagi, dana.poin_dasar), 0
    kas.terkunci += kurang
    dana.bonus, dana.kas_dikunci, dana.push_aktif = bonus, kurang, True
    return bonus


def beri_poin(dana):
    """Dipanggil setelah kode benar. Mengembalikan poin untuk responden.

    Cek kode, klaim ganda, dan deadline dilakukan sebelum memanggil ini.
    """
    if dana.selesai or dana.terisi >= dana.target:
        raise ValueError("Survei sudah ditutup")
    poin = dana.poin_dasar + dana.bonus
    dana.terisi += 1
    dana.total_poin += poin
    return poin


def selesaikan(dana, kas):
    """Dipanggil saat kuota penuh atau deadline lewat. Mengembalikan refund."""
    if dana.selesai:
        raise ValueError("Survei sudah diselesaikan")
    refund = 0
    if dana.terisi < dana.target:
        refund = max(0, dana.harga - dana.porsi_kas - dana.total_poin)
    # porsi_kas sudah masuk saat bayar; sisanya bisa positif atau negatif
    kas.saldo += dana.harga - dana.porsi_kas - dana.total_poin - refund
    kas.terkunci -= dana.kas_dikunci
    dana.kas_dikunci = 0
    dana.selesai = True
    return refund
