"""Penghubung dana.py ke database.

dana.py tetap Python murni. File ini hanya mengambil data dari model,
memanggil fungsi di dana.py, lalu menyimpan hasilnya kembali.

Memakai dari models.py: Survey.expires_at (deadline, atau created_at + 7 hari
untuk survei lama), Survey.dana (Dana.ke_dataclass / simpan_dari), dan
Kas.ambil / ke_dataclass / simpan_dari.
"""
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from . import dana as dana_logic
from .models import Kas, Survey

BATAS_PUSH = timedelta(days=3)


def proses_survei(survey, sekarang=None):
    """Proses satu survei. Mengembalikan (aksi, refund).

    aksi: "push", "selesai", atau None jika tidak ada yang berubah.
    """
    sekarang = sekarang or timezone.now()
    with transaction.atomic():
        # muat ulang: klaim responden bisa mengubah terisi sejak survei diambil
        survey.dana.refresh_from_db()
        kas = Kas.ambil()
        k = kas.ke_dataclass()
        d = survey.dana.ke_dataclass()

        if d.selesai:
            return None, 0

        deadline = survey.expires_at
        penuh = d.terisi >= d.target
        lewat = sekarang >= deadline

        if penuh or lewat:
            refund = dana_logic.selesaikan(d, k)
            aksi = "selesai"
        elif not d.push_aktif and deadline - sekarang <= BATAS_PUSH:
            dana_logic.mulai_push(d, k)
            refund, aksi = 0, "push"
        else:
            return None, 0

        survey.dana.simpan_dari(d)
        kas.simpan_dari(k)
        return aksi, refund


def proses_semua_survei(sekarang=None):
    """Cek semua survei yang belum selesai.

    Panggil saat halaman survei dibuka, atau lewat management command.
    Mengembalikan daftar (survey, refund) untuk survei yang baru selesai,
    supaya pemanggil bisa menambahkan refund ke saldo peneliti.
    """
    sekarang = sekarang or timezone.now()
    selesai = []
    aktif = Survey.objects.select_related("dana").filter(dana__selesai=False)
    for survey in aktif:
        aksi, refund = proses_survei(survey, sekarang)
        if aksi == "selesai":
            selesai.append((survey, refund))
    return selesai