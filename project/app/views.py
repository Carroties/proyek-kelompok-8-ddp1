import json
from datetime import timedelta

from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.db import transaction
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_POST

from . import dana as dana_logic
from .klaim import proses_klaim
from .layanan_dana import cek_semua_survei
from .models import (
    MIN_DEADLINE_DAYS,
    SURVEY_ACTIVE_DAYS,
    Dana,
    Kas,
    Klaim,
    Survey,
    saldo_poin,
)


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
    """Ubah satu objek Survey menjadi dict JSON (completion_code & bonus pra-push disembunyikan)."""
    dana_obj = getattr(survey, 'dana', None)
    push_aktif = bool(dana_obj and dana_obj.push_aktif)
    bonus = dana_obj.bonus if push_aktif else 0
    poin_dasar = dana_obj.poin_dasar if dana_obj else 0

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
        'terisi': dana_obj.terisi if dana_obj else 0,
        'estimasi': dana_obj.estimasi if dana_obj else '',
        'poin_dasar': poin_dasar,
        'bonus': bonus,
        'poin_per_klaim': poin_dasar + bonus,
        'push_aktif': push_aktif,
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

    cek_semua_survei()
    poin = saldo_poin(request.user)
    my_surveys = Survey.objects.filter(owner=request.user).select_related('dana').order_by('-created_at')
    my_claims = (
        Klaim.objects.filter(user=request.user, berhasil_at__isnull=False)
        .select_related('survey')
        .order_by('-berhasil_at')
    )

    return render(
        request,
        'app/profile.html',
        {
            'saved': saved,
            'error': error,
            'poin': poin,
            'my_surveys': my_surveys,
            'my_claims': my_claims,
        },
    )


# ---------- API & Halaman Survei ----------


def list_surveys(request):
    """GET: daftar survei yang masih aktif (survei push di urutan atas), bisa dicari dan difilter."""
    cek_semua_survei()

    cutoff = timezone.now() - timedelta(days=SURVEY_ACTIVE_DAYS)
    surveys = Survey.objects.select_related('dana').filter(
        Q(dana__selesai=False) | Q(dana__isnull=True, created_at__gte=cutoff)
    )

    q = request.GET.get('q', '').strip()
    if q:
        surveys = surveys.filter(Q(title__icontains=q) | Q(sender_name__icontains=q))

    prodi = request.GET.get('prodi', '').strip()
    if prodi:
        surveys = surveys.filter(Q(target_prodi__iexact=prodi) | Q(target_prodi=''))

    angkatan = request.GET.get('angkatan', '').strip()
    if angkatan:
        surveys = surveys.filter(Q(target_angkatan=angkatan) | Q(target_angkatan=''))

    survey_list = list(surveys)
    survey_list.sort(
        key=lambda s: (bool(getattr(s, 'dana', None) and s.dana.push_aktif), s.created_at),
        reverse=True,
    )
    return JsonResponse({'surveys': [serialize_survey(s) for s in survey_list]})


def create_survey(request):
    """POST: peneliti memasang survei baru dengan estimasi_waktu & bayar_paket."""
    if not request.user.is_authenticated:
        return JsonResponse(
            {'error': 'Silakan masuk terlebih dahulu untuk memasang survei.'},
            status=401,
        )

    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)
    if not isinstance(data, dict):
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    required = ['title', 'link', 'sender_name', 'contact', 'completion_code']
    missing = [field for field in required if not str(data.get(field) or '').strip()]
    if missing:
        return JsonResponse({'error': f'Isian wajib belum lengkap: {", ".join(missing)}'}, status=400)

    try:
        URLValidator()(str(data['link']).strip())
    except ValidationError:
        return JsonResponse({'error': 'Link tidak valid'}, status=400)

    counts, err = _extract_question_counts(data)
    if err:
        return JsonResponse({'error': err}, status=400)

    try:
        estimasi = dana_logic.estimasi_waktu(counts)
    except ValueError as exc:
        return JsonResponse({'error': str(exc)}, status=400)

    total_seconds = sum(dana_logic.DETIK[k] * v for k, v in counts.items())
    duration_minutes = max(1, round(total_seconds / 60))

    target = parse_positive_int(data.get('quota'), None)
    if target is None:
        return JsonResponse({'error': 'Pilih target responden dari paket yang tersedia.'}, status=400)

    deadline_days = parse_positive_int(data.get('deadline_days'), MIN_DEADLINE_DAYS)
    if deadline_days is None or deadline_days < MIN_DEADLINE_DAYS:
        return JsonResponse(
            {'error': f'Deadline minimal {MIN_DEADLINE_DAYS} hari.'},
            status=400,
        )

    with transaction.atomic():
        kas = Kas.ambil()
        kas_dc = kas.ke_dataclass()
        try:
            dana_dc = dana_logic.bayar_paket(estimasi, target, kas_dc)
        except ValueError as exc:
            return JsonResponse({'error': str(exc)}, status=400)

        kas.simpan_dari(kas_dc)
        survey = Survey.objects.create(
            owner=request.user,
            title=str(data['title']).strip(),
            link=str(data['link']).strip(),
            sender_name=str(data['sender_name']).strip(),
            contact=str(data['contact']).strip(),
            reward=str(data.get('reward') or '').strip(),
            completion_code=str(data['completion_code']).strip(),
            duration_minutes=duration_minutes,
            quota=target,
            target_prodi=str(data.get('target_prodi') or '').strip(),
            target_angkatan=str(data.get('target_angkatan') or '').strip(),
            deadline=timezone.now() + timedelta(days=deadline_days),
            q_pilihan=counts['pilihan'],
            q_skala=counts['skala'],
            q_grid=counts['grid'],
            q_singkat=counts['singkat'],
            q_esai=counts['esai'],
        )
        Dana.objects.create(
            survey=survey,
            estimasi=dana_dc.estimasi,
            target=dana_dc.target,
            harga=dana_dc.harga,
            poin_dasar=dana_dc.poin_dasar,
            dana_push=dana_dc.dana_push,
            porsi_kas=dana_dc.porsi_kas,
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
    poin = saldo_poin(request.user) if request.user.is_authenticated else 0
    return render(request, 'app/surveys.html', {'poin': poin})
