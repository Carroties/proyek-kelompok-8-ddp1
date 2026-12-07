from datetime import timedelta

from django.contrib.auth.models import AnonymousUser, User
from django.test import TestCase
from django.utils import timezone

from . import dana as dana_logic
from .klaim import proses_klaim
from .models import DANA_FIELDS, Dana, Survey, saldo_poin

KODE = 'ABC123'


def buat_survei(owner, deadline_hari=7):
    survey = Survey.objects.create(
        title='Survei tes', link='https://forms.gle/contoh', sender_name='Peneliti',
        contact='@peneliti', owner=owner, completion_code=KODE,
        deadline=timezone.now() + timedelta(days=deadline_hari),
    )
    d = dana_logic.bayar_paket('6-10', 50, dana_logic.Kas())   # poin dasar 700
    Dana.objects.create(survey=survey, **{f: getattr(d, f) for f in DANA_FIELDS})
    return survey


class TesKlaim(TestCase):
    def setUp(self):
        self.peneliti = User.objects.create_user('peneliti', password='rahasia123')
        self.responden = User.objects.create_user('responden', password='rahasia123')
        self.survey = buat_survei(self.peneliti)

    def klaim(self, kode, user=None):
        return proses_klaim(user or self.responden, self.survey.id, kode)

    def test_kode_benar_dapat_poin(self):
        hasil = self.klaim(KODE)
        self.assertTrue(hasil['ok'])
        self.assertEqual(hasil['poin'], 700)
        self.assertEqual(saldo_poin(self.responden), 700)
        self.assertEqual(Dana.objects.get(survey=self.survey).terisi, 1)

    def test_tidak_bisa_klaim_dua_kali(self):
        self.klaim(KODE)
        self.assertFalse(self.klaim(KODE)['ok'])
        self.assertEqual(saldo_poin(self.responden), 700)

    def test_tidak_bisa_klaim_survei_sendiri(self):
        self.assertFalse(self.klaim(KODE, user=self.peneliti)['ok'])

    def test_belum_login(self):
        self.assertFalse(self.klaim(KODE, user=AnonymousUser())['ok'])

    def test_salah_tiga_kali_terkunci(self):
        self.assertEqual(self.klaim('salah')['sisa_coba'], 2)
        self.assertEqual(self.klaim('salah')['sisa_coba'], 1)
        self.assertEqual(self.klaim('salah')['sisa_coba'], 0)
        self.assertFalse(self.klaim(KODE)['ok'])        # kode benar pun ditolak
        self.assertEqual(saldo_poin(self.responden), 0)

    def test_kuota_penuh(self):
        dana = Dana.objects.get(survey=self.survey)
        dana.terisi = dana.target
        dana.save()
        self.assertFalse(self.klaim(KODE)['ok'])

    def test_deadline_lewat(self):
        self.survey.deadline = timezone.now() - timedelta(days=1)
        self.survey.save()
        self.assertFalse(self.klaim(KODE)['ok'])
