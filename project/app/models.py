from datetime import timedelta
from django.db import models
from django.utils import timezone

class Survey(models.Model):
    title = models.CharField(max_length=200)
    link = models.URLField()
    sender_name = models.CharField(max_length=100)
    contract = models.CharField(max_length=100)
    reward = models.CharField(max_length=150, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    @property
    def expires_at(self):
        return self.created_at + timedelta(days=3)

    def __str__(self):
        return self.title