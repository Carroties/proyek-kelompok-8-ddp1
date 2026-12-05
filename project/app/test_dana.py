import unittest

try:
    from .dana import PAKET, Kas, bayar_paket, beri_poin, estimasi_waktu, mulai_push, selesaikan
except ImportError:
    from dana import PAKET, Kas, bayar_paket, beri_poin, estimasi_waktu, mulai_push, selesaikan


def jalankan(estimasi, target, sebelum, sesudah, kas=None):
    kas = kas or Kas()
    awal = kas.saldo
    d = bayar_paket(estimasi, target, kas)
    for _ in range(sebelum):
        beri_poin(d)
    mulai_push(d, kas)
    for _ in range(sesudah):
        beri_poin(d)
    refund = selesaikan(d, kas)
    return d, refund, kas.saldo - awal, kas


class TesDana(unittest.TestCase):
    def test_estimasi(self):
        self.assertEqual(estimasi_waktu({"pilihan": 30}), "1-5")
        self.assertEqual(estimasi_waktu({"pilihan": 15, "skala": 20, "esai": 2}), "6-10")
        self.assertEqual(estimasi_waktu({"esai": 11}), ">10")

    def test_penuh_setelah_push(self):
        d, refund, kas_bersih, _ = jalankan(">10", 100, 60, 40)
        self.assertEqual((d.bonus, d.total_poin, refund, kas_bersih), (750, 135_000, 0, 15_000))

    def test_tetap_kurang(self):
        d, refund, kas_bersih, _ = jalankan(">10", 100, 60, 20)
        self.assertEqual((d.total_poin, refund, kas_bersih), (99_000, 36_000, 15_000))

    def test_kas_habis_tidak_menjanjikan_minimum(self):
        kas = Kas(saldo=0, terkunci=0)
        d = bayar_paket("1-5", 100, kas)
        kas.terkunci = kas.saldo
        self.assertEqual(mulai_push(d, kas), 50)

    def test_target_tidak_valid(self):
        with self.assertRaises(ValueError):
            bayar_paket(">10", 300, Kas())

    def test_semua_kemungkinan_uang_seimbang(self):
        for est, p in PAKET.items():
            for target in p["target"]:
                for sebelum in range(0, target, 7):
                    for sesudah in (0, (target - sebelum) // 2, target - sebelum):
                        d, refund, kas_bersih, kas = jalankan(est, target, sebelum, sesudah)
                        self.assertEqual(d.total_poin + refund + kas_bersih, d.harga)
                        self.assertTrue(50_000 <= d.harga <= 300_000)
                        self.assertGreaterEqual(refund, 0)
                        self.assertGreaterEqual(kas.saldo, 0)
                        self.assertEqual(kas.terkunci, 0)


if __name__ == "__main__":
    unittest.main()
