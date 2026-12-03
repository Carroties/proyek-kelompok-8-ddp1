from datetime import timedelta
from django.db import models
from django.utils import timezone

# Berapa hari survei tampil di daftar.
# Cukup ubah angka ini kalau kelompok sepakat angka lain (misalnya 3).
SURVEY_ACTIVE_DAYS = 7

class Survey(models.Model):
    title = models.CharField(max_length=200)
    link = models.URLField()
    sender_name = models.CharField(max_length=100)
    contact = models.CharField(max_length=100)          # dulu: contract (typo)
    reward = models.CharField(max_length=150, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    @property
    def expires_at(self):
        return self.created_at + timedelta(days=SURVEY_ACTIVE_DAYS)

    @property
    def is_expired(self):
        return timezone.now() >= self.expires_at

    def __str__(self):
        return self.title