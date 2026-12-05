import json
from datetime import timedelta

from django.db.models import Q
from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.http import JsonResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt

from .models import SURVEY_ACTIVE_DAYS, Survey

# Nilai bawaan kalau peneliti tidak mengisi kolom angka
DEFAULT_DURATION_MINUTES = 10
DEFAULT_QUOTA = 50


def serialize_survey(survey):
    """Ubah satu objek Survey menjadi dict supaya bisa dikirim sebagai JSON."""
    return {
        'id': survey.id,
        'title': survey.title,
        'link': survey.link,
        'sender_name': survey.sender_name,
        'contact': survey.contact,
        'reward': survey.reward,
        'duration_minutes': survey.duration_minutes,
        'quota': survey.quota,
        'target_prodi': survey.target_prodi,
        'target_angkatan': survey.target_angkatan,
        'created_at': survey.created_at.isoformat(),
        'expires_at': survey.expires_at.isoformat(),
    }


def parse_positive_int(value, default):
    """
    Ubah input jadi angka bulat >= 1.
    - Kosong (tidak dikirim / "") -> pakai default.
    - Bukan angka atau < 1      -> kembalikan None (artinya: tidak valid).
    """
    if value is None or str(value).strip() == '':
        return default
    if isinstance(value, bool):  # true/false di JSON jangan dianggap angka
        return None
    try:
        number = int(str(value).strip())
    except ValueError:
        return None
    if number < 1:
        return None
    return number


def list_surveys(request):
    """GET: daftar survei yang masih aktif, bisa dicari dan difilter."""
    cutoff = timezone.now() - timedelta(days=SURVEY_ACTIVE_DAYS)
    surveys = Survey.objects.filter(created_at__gte=cutoff)

    # ?q=skripsi -> cari di judul atau nama peneliti (huruf besar/kecil tidak masalah)
    q = request.GET.get('q', '').strip()
    if q:
        surveys = surveys.filter(Q(title__icontains=q) | Q(sender_name__icontains=q))

    # ?prodi=Ilmu Komputer -> survei untuk prodi itu + survei untuk semua prodi (kosong)
    prodi = request.GET.get('prodi', '').strip()
    if prodi:
        surveys = surveys.filter(Q(target_prodi__iexact=prodi) | Q(target_prodi=''))

    # ?angkatan=2024 -> survei untuk angkatan itu + survei untuk semua angkatan (kosong)
    angkatan = request.GET.get('angkatan', '').strip()
    if angkatan:
        surveys = surveys.filter(Q(target_angkatan=angkatan) | Q(target_angkatan=''))

    surveys = surveys.order_by('-created_at')
    return JsonResponse({'surveys': [serialize_survey(s) for s in surveys]})


def create_survey(request):
    """POST: peneliti memasang survei baru."""
    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)
    if not isinstance(data, dict):
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    # 1. Kolom teks wajib
    required = ['title', 'link', 'sender_name', 'contact']
    missing = [field for field in required if not str(data.get(field) or '').strip()]
    if missing:
        return JsonResponse({'error': f'Missing fields: {", ".join(missing)}'}, status=400)

    try:
        URLValidator()(str(data['link']).strip())
    except ValidationError:
        return JsonResponse({'error': 'Link tidak valid'}, status=400)

    # 2. Kolom angka (boleh kosong -> default)
    duration = parse_positive_int(data.get('duration_minutes'), DEFAULT_DURATION_MINUTES)
    quota = parse_positive_int(data.get('quota'), DEFAULT_QUOTA)
    invalid = []
    if duration is None:
        invalid.append('duration_minutes')
    if quota is None:
        invalid.append('quota')
    if invalid:
        return JsonResponse(
            {'error': f'Harus angka bulat minimal 1: {", ".join(invalid)}'},
            status=400,
        )

    # 3. Simpan
    survey = Survey.objects.create(
        title=str(data['title']).strip(),
        link=str(data['link']).strip(),
        sender_name=str(data['sender_name']).strip(),
        contact=str(data['contact']).strip(),
        reward=str(data.get('reward') or '').strip(),
        duration_minutes=duration,
        quota=quota,
        target_prodi=str(data.get('target_prodi') or '').strip(),     # kosong = semua prodi
        target_angkatan=str(data.get('target_angkatan') or '').strip(),  # kosong = semua angkatan
    )
    return JsonResponse(serialize_survey(survey), status=201)


@csrf_exempt  # Sementara: supaya fetch() dari JS bisa POST tanpa token CSRF
def surveys_api(request):
    if request.method == 'GET':
        return list_surveys(request)
    if request.method == 'POST':
        return create_survey(request)
    return JsonResponse({'error': 'Method not allowed'}, status=405)


def surveys_page(request):
    """Halaman papan survei (HTML). Datanya diambil oleh surveys.js dari surveys_api."""
    return render(request, 'app/surveys.html')
