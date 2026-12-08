import json
from datetime import timedelta

from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_POST

from . import dana as dana_logic
from .klaim import proses_klaim
from .models import SURVEY_ACTIVE_DAYS, Survey

DEFAULT_DURATION_MINUTES = 10
DEFAULT_QUOTA = 50


def parse_non_negative_int(value, default=0):
    if value is None or str(value).strip() == '':
        return default
    if isinstance(value, bool):
        return None
    try:
        number = int(str(value).strip())
    except ValueError:
        return None
    if number < 0:
        return None
    return number


def parse_positive_int(value, default):
    number = parse_non_negative_int(value, default=default)
    if number is None or number < 1:
        return None
    return number


def serialize_survey(survey):
    """Ubah satu objek Survey menjadi dict supaya bisa dikirim sebagai JSON."""
    return {
        'id': survey.id,
        'owner_id': survey.owner_id,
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


def _extract_question_counts(data):
    fields = {
        'pilihan': 'q_pilihan',
        'skala': 'q_skala',
        'grid': 'q_grid',
        'singkat': 'q_singkat',
        'esai': 'q_esai',
    }
    counts = {}
    for key, payload_key in fields.items():
        val = parse_non_negative_int(data.get(payload_key), default=0)
        if val is None:
            return None, f'Jumlah soal {key} harus angka bulat minimal 0.'
        counts[key] = val
    return counts, None


# ---------- Halaman Akun (Auth & Profil) ----------


def login_page(request):
    if request.user.is_authenticated:
        return redirect('home')

    error = ''
    username = ''
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            return redirect('home')
        error = 'Username atau kata sandi salah.'

    return render(request, 'app/login.html', {'error': error, 'username': username})


def register_page(request):
    if request.user.is_authenticated:
        return redirect('home')

    error = ''
    form_data = {}
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        full_name = request.POST.get('full_name', '').strip()
        email = request.POST.get('email', '').strip()
        password = request.POST.get('password', '')
        password_confirm = request.POST.get('password_confirm', '')
        form_data = {
            'username': username,
            'full_name': full_name,
            'email': email,
        }

        if not username or not full_name or not email or not password:
            error = 'Username, nama, email, dan kata sandi wajib diisi.'
        elif password != password_confirm:
            error = 'Ulangi kata sandi tidak cocok.'
        elif len(password) < 6:
            error = 'Kata sandi minimal 6 karakter.'
        elif User.objects.filter(username=username).exists():
            error = 'Username sudah dipakai. Pilih username lain.'
        else:
            user = User.objects.create_user(
                username=username,
                email=email,
                password=password,
                first_name=full_name,
            )
            login(request, user)
            return redirect('home')

    return render(request, 'app/register.html', {'error': error, 'form_data': form_data})


@require_POST
def logout_view(request):
    logout(request)
    return redirect('home')


@login_required(login_url='login_page')
def profile_page(request):
    saved = False
    error = ''

    if request.method == 'POST':
        full_name = request.POST.get('full_name', '').strip()
        email = request.POST.get('email', '').strip()
        if not full_name:
            error = 'Nama tidak boleh kosong.'
        else:
            request.user.first_name = full_name
            request.user.email = email
            request.user.save()
            saved = True

    return render(
        request,
        'app/profile.html',
        {'saved': saved, 'error': error},
    )


# ---------- API & Halaman Survei ----------


def list_surveys(request):
    """GET: daftar survei yang masih aktif, bisa dicari dan difilter."""
    cutoff = timezone.now() - timedelta(days=SURVEY_ACTIVE_DAYS)
    surveys = Survey.objects.filter(created_at__gte=cutoff)

    q = request.GET.get('q', '').strip()
    if q:
        surveys = surveys.filter(Q(title__icontains=q) | Q(sender_name__icontains=q))

    prodi = request.GET.get('prodi', '').strip()
    if prodi:
        surveys = surveys.filter(Q(target_prodi__iexact=prodi) | Q(target_prodi=''))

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

    required = ['title', 'link', 'sender_name', 'contact']
    missing = [field for field in required if not str(data.get(field) or '').strip()]
    if missing:
        return JsonResponse({'error': f'Missing fields: {", ".join(missing)}'}, status=400)

    try:
        URLValidator()(str(data['link']).strip())
    except ValidationError:
        return JsonResponse({'error': 'Link tidak valid'}, status=400)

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

    survey = Survey.objects.create(
        title=str(data['title']).strip(),
        link=str(data['link']).strip(),
        sender_name=str(data['sender_name']).strip(),
        contact=str(data['contact']).strip(),
        reward=str(data.get('reward') or '').strip(),
        duration_minutes=duration,
        quota=quota,
        target_prodi=str(data.get('target_prodi') or '').strip(),
        target_angkatan=str(data.get('target_angkatan') or '').strip(),
    )
    return JsonResponse(serialize_survey(survey), status=201)


def surveys_api(request):
    if request.method == 'GET':
        return list_surveys(request)
    if request.method == 'POST':
        return create_survey(request)
    return JsonResponse({'error': 'Method not allowed'}, status=405)


@require_POST
def estimate_api(request):
    """POST: hitung estimasi waktu & daftar harga paket dari dana.py."""
    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)
    if not isinstance(data, dict):
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    counts, err = _extract_question_counts(data)
    if err:
        return JsonResponse({'error': err}, status=400)

    try:
        estimasi = dana_logic.estimasi_waktu(counts)
    except ValueError as exc:
        return JsonResponse({'error': str(exc)}, status=400)

    paket = dana_logic.PAKET[estimasi]
    total_seconds = sum(dana_logic.DETIK[k] * v for k, v in counts.items())
    return JsonResponse({
        'estimasi': estimasi,
        'duration_minutes': max(1, round(total_seconds / 60)),
        'poin_dasar': paket['harga'] * dana_logic.PERSEN_DASAR // 100,
        'options': [
            {'target': t, 'harga': paket['harga'] * t}
            for t in paket['target']
        ],
    })


@require_POST
def claim_api(request, survey_id):
    """POST: responden klaim insentif pakai kode penyelesaian.

    Semua pengecekan syarat ada di klaim.py (proses_klaim).
    View ini cuma membaca kode dari JSON lalu meneruskan hasilnya.
    """
    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({'ok': False, 'pesan': 'Data tidak valid.'}, status=400)
    if not isinstance(data, dict):
        return JsonResponse({'ok': False, 'pesan': 'Data tidak valid.'}, status=400)

    kode = str(data.get('code') or '')
    hasil = proses_klaim(request.user, survey_id, kode)
    return JsonResponse(hasil, status=200 if hasil['ok'] else 400)


@ensure_csrf_cookie
def surveys_page(request):
    """Halaman papan survei (HTML). Datanya diambil oleh surveys.js dari surveys_api."""
    return render(request, 'app/surveys.html')
