"""Penghubung dana.py ke database.

dana.py tetap Python murni. File ini hanya mengambil data dari model,
memanggil fungsi di dana.py, lalu menyimpan hasilnya kembali.

Aturan (semuanya dicek setiap daftar survei dibuka):
  - Kuota penuh atau deadline lewat -> selesaikan (hitung refund)
  - Push (sekali saja) jika dengan laju pengisian sekarang survei
    diperkirakan tidak mencapai target:
        laju     = klaim berhasil dalam 3 hari terakhir / 3
        proyeksi = terisi + laju x sisa hari
        push jika proyeksi < MARGIN_PERSEN% target
    Hanya dinilai saat sisa waktu <= JENDELA_PUSH_HARI.
"""
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from . import dana as dana_logic
from .models import Kas, Klaim, Survey

# Survei mulai dinilai untuk push saat sisa waktunya sudah sekian hari.
JENDELA_PUSH_HARI = 5
# Laju dihitung dari sekian hari terakhir (survei yang lebih muda: sejak awal).
JENDELA_LAJU_HARI = 3
# Push hanya jika proyeksi di bawah persen ini dari target. Selisih kecil
# dianggap wajar, karena laju harian tidak pernah tetap.
MARGIN_PERSEN = 90
# Hari berjalan dihitung minimal segini, supaya survei yang baru dibuat
# (misalnya untuk demo lewat admin) tidak membagi dengan nol.
HARI_MINIMUM = 1


def hitung_laju(survey, terisi, sekarang):
    """Responden per hari."""
    umur = (sekarang - survey.created_at).total_seconds() / 86400
    if umur < JENDELA_LAJU_HARI:
        return terisi / max(umur, HARI_MINIMUM)
    terbaru = Klaim.objects.filter(
        survey=survey,
        berhasil_at__gte=sekarang - timedelta(days=JENDELA_LAJU_HARI),
    ).count()
    return terbaru / JENDELA_LAJU_HARI


def perlu_push(terisi, target, laju, sisa_hari):
    """True jika dengan laju ini survei diperkirakan tidak mencapai target."""
    if sisa_hari > JENDELA_PUSH_HARI:
        return False
    proyeksi = terisi + laju * sisa_hari
    return proyeksi * 100 < target * MARGIN_PERSEN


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

        sisa_hari = (survey.expires_at - sekarang).total_seconds() / 86400

        if d.terisi >= d.target or sisa_hari <= 0:
            refund = dana_logic.selesaikan(d, k)
            aksi = "selesai"
        elif not d.push_aktif and perlu_push(
            d.terisi, d.target, hitung_laju(survey, d.terisi, sekarang), sisa_hari
        ):
            dana_logic.mulai_push(d, k)
            refund, aksi = 0, "push"
        else:
            return None, 0

        survey.dana.simpan_dari(d)
        kas.simpan_dari(k)
        return aksi, refund


def cek_semua_survei(sekarang=None):
    """Satu pintu untuk views.py: cukup panggil  cek_semua_survei()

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
