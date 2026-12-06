from datetime import timedelta
from django.conf import settings
from django.db import models
from django.utils import timezone

from . import dana as dana_logic   # dana.py dari Keith (Python murni)

# Berapa hari survei tampil di daftar (untuk survei lama yang belum punya deadline).
# Cukup ubah angka ini kalau kelompok sepakat angka lain (misalnya 3).
SURVEY_ACTIVE_DAYS = 7
MIN_DEADLINE_DAYS = 7    # deadline minimal 7 hari dari sekarang (spesifikasi Keith)
MAX_SALAH_KODE = 3       # responden boleh salah memasukkan kode paling banyak 3 kali


class Survey(models.Model):
    title = models.CharField(max_length=200)
    link = models.URLField()
    sender_name = models.CharField(max_length=100)
    contact = models.CharField(max_length=100)          # dulu: contract (typo)
    reward = models.CharField(max_length=150, blank=True)
    duration_minutes = models.PositiveIntegerField(default=10)   # perkiraan lama mengisi
    quota = models.PositiveIntegerField(default=50)              # jumlah responden dibutuhkan
    target_prodi = models.CharField(max_length=100, blank=True)  # kosong = semua prodi
    target_angkatan = models.CharField(max_length=20, blank=True)  # contoh: "2024"; kosong = semua
    created_at = models.DateTimeField(auto_now_add=True)

    # ---------- Kolom baru: pemilik, kode, deadline, jumlah soal ----------
    owner = models.ForeignKey(           # akun yang memasang survei
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,       # akun dihapus -> survei tetap ada, owner jadi kosong
        null=True, blank=True,           # boleh kosong supaya survei lama tidak error
        related_name='surveys',
    )
    completion_code = models.CharField(max_length=50, blank=True)  # RAHASIA: jangan ditulis di serialize_survey
    deadline = models.DateTimeField(null=True, blank=True)         # kosong = survei lama (pakai 7 hari)
    # Jumlah soal per jenis -> dipakai dana.estimasi_waktu(). Nama sama dengan views.py Ashraf.
    q_pilihan = models.PositiveIntegerField(default=0)   # pilihan ganda / checkbox / dropdown
    q_skala = models.PositiveIntegerField(default=0)
    q_grid = models.PositiveIntegerField(default=0)
    q_singkat = models.PositiveIntegerField(default=0)
    q_esai = models.PositiveIntegerField(default=0)

    @property
    def expires_at(self):
        if self.deadline:
            return self.deadline
        return self.created_at + timedelta(days=SURVEY_ACTIVE_DAYS)

    @property
    def is_expired(self):
        return timezone.now() >= self.expires_at

    def jumlah_soal(self):
        """Bentuk dict yang diminta dana.estimasi_waktu()."""
        return {
            'pilihan': self.q_pilihan,
            'skala': self.q_skala,
            'grid': self.q_grid,
            'singkat': self.q_singkat,
            'esai': self.q_esai,
        }

    def __str__(self):
        return self.title


# Nama kolom yang sama persis dengan @dataclass Dana di dana.py.
DANA_FIELDS = [
    'estimasi', 'target', 'harga', 'poin_dasar', 'dana_push', 'porsi_kas',
    'terisi', 'total_poin', 'bonus', 'kas_dikunci', 'push_aktif', 'selesai',
]


class Dana(models.Model):
    """Keuangan satu survei. Isinya sama dengan Dana di dana.py."""
    survey = models.OneToOneField(Survey, on_delete=models.CASCADE, related_name='dana')
    estimasi = models.CharField(max_length=10)        # "1-5", "6-10", atau ">10"
    target = models.PositiveIntegerField()
    harga = models.PositiveIntegerField()
    poin_dasar = models.PositiveIntegerField()
    dana_push = models.PositiveIntegerField()
    porsi_kas = models.PositiveIntegerField()
    terisi = models.PositiveIntegerField(default=0)
    total_poin = models.PositiveIntegerField(default=0)
    bonus = models.PositiveIntegerField(default=0)
    kas_dikunci = models.PositiveIntegerField(default=0)
    push_aktif = models.BooleanField(default=False)
    selesai = models.BooleanField(default=False)

    def ke_dataclass(self):
        """Database -> Dana versi dana.py, supaya bisa dipakai fungsi Keith."""
        return dana_logic.Dana(**{f: getattr(self, f) for f in DANA_FIELDS})

    def simpan_dari(self, d):
        """Dana versi dana.py (sesudah diubah fungsi Keith) -> simpan ke database."""
        for f in DANA_FIELDS:
            setattr(self, f, getattr(d, f))
        self.save()

    def __str__(self):
        return f'Dana: {self.survey}'


class Kas(models.Model):
    """Kas website. Cukup satu baris (pk=1)."""
    saldo = models.IntegerField(default=100_000)   # IntegerField: bisa minus kalau rugi
    terkunci = models.IntegerField(default=0)

    @classmethod
    def ambil(cls):
        """Ambil baris kas; kalau belum ada, buat otomatis."""
        kas, _ = cls.objects.get_or_create(pk=1)
        return kas

    def ke_dataclass(self):
        return dana_logic.Kas(saldo=self.saldo, terkunci=self.terkunci)

    def simpan_dari(self, k):
        self.saldo = k.saldo
        self.terkunci = k.terkunci
        self.save()

    def __str__(self):
        return f'Kas: {self.saldo}'


class Klaim(models.Model):
    """Catatan: user X mencoba mengklaim insentif survei Y."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='klaim')
    survey = models.ForeignKey(Survey, on_delete=models.CASCADE, related_name='klaim')
    salah = models.PositiveIntegerField(default=0)         # berapa kali salah kode
    poin = models.PositiveIntegerField(default=0)          # 0 = belum berhasil
    berhasil_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            # satu akun hanya boleh punya satu klaim per survei
            models.UniqueConstraint(fields=['user', 'survey'], name='satu_klaim_per_survei'),
        ]

    @property
    def berhasil(self):
        return self.berhasil_at is not None

    @property
    def terkunci(self):
        """Sudah salah 3x dan belum berhasil -> tidak boleh coba lagi."""
        return not self.berhasil and self.salah >= MAX_SALAH_KODE

    def __str__(self):
        return f'{self.user} - {self.survey}'


def saldo_poin(user):
    """Total poin user = jumlah poin semua klaimnya."""
    total = Klaim.objects.filter(user=user).aggregate(total=models.Sum('poin'))['total']
    return total or 0
