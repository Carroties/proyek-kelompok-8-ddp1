"""Logika klaim insentif: cek syarat satu per satu, lalu beri poin.

Nanti dipanggil dari views.py. Hasilnya selalu dict:
{"ok": True/False, "pesan": "...", "poin": angka, "sisa_coba": angka atau None}
"""
from django.db import transaction
from django.utils import timezone

from . import dana as dana_logic
from .models import MAX_SALAH_KODE, Klaim, Survey


def gagal(pesan, sisa_coba=None):
    return {'ok': False, 'pesan': pesan, 'poin': 0, 'sisa_coba': sisa_coba}


def proses_klaim(user, survey_id, kode):
    # Syarat 1: harus login
    if not user.is_authenticated:
        return gagal('Masuk dulu untuk klaim insentif.')

    kode = (kode or '').strip()
    if not kode:
        return gagal('Isi dulu kodenya.')

    # atomic: semua perubahan di bawah disimpan bersamaan, atau tidak sama sekali
    with transaction.atomic():
        # select_for_update: "kunci" survei ini sebentar, supaya dua orang
        # yang klaim bersamaan tidak membuat kuota terlewati
        survey = Survey.objects.select_for_update().filter(pk=survey_id).first()
        if survey is None:
            return gagal('Survei tidak ditemukan.')

        # Syarat 2: bukan survei sendiri
        if survey.owner_id == user.id:
            return gagal('Tidak bisa klaim survei sendiri.')

        # Syarat 3: survei masih buka
        dana = getattr(survey, 'dana', None)     # None kalau survei lama (belum bayar paket)
        if dana is None or not survey.completion_code:
            return gagal('Survei ini belum bisa diklaim.')
        if dana.selesai or survey.is_expired:
            return gagal('Survei sudah ditutup.')
        if dana.terisi >= dana.target:
            return gagal('Kuota survei sudah penuh.')

        # Syarat 4: belum pernah berhasil, belum salah 3 kali
        klaim, _ = Klaim.objects.get_or_create(user=user, survey=survey)
        if klaim.berhasil:
            return gagal('Kamu sudah klaim survei ini.')
        if klaim.terkunci:
            return gagal('Kode salah 3 kali. Survei ini tidak bisa kamu klaim lagi.', sisa_coba=0)

        # Syarat 5: kode harus benar
        if kode != survey.completion_code.strip():
            klaim.salah += 1
            klaim.save()
            sisa = MAX_SALAH_KODE - klaim.salah
            if sisa <= 0:
                return gagal('Kode salah. Kesempatanmu habis.', sisa_coba=0)
            return gagal(f'Kode salah. Sisa {sisa} kali lagi.', sisa_coba=sisa)

        # Semua lolos -> beri poin pakai fungsi Keith
        d = dana.ke_dataclass()
        poin = dana_logic.beri_poin(d)   # terisi +1, total_poin bertambah
        dana.simpan_dari(d)

        klaim.poin = poin
        klaim.berhasil_at = timezone.now()
        klaim.save()

    return {'ok': True, 'pesan': f'Berhasil! Kamu dapat {poin} poin.', 'poin': poin, 'sisa_coba': None}
