import json
from datetime import timedelta

from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from .models import SURVEY_ACTIVE_DAYS, Survey


class SurveyPageTests(TestCase):
    def test_home_and_survei_routes_render_and_set_csrf_cookie(self):
        for route_name in ('home', 'surveys_page'):
            response = self.client.get(reverse(route_name))
            self.assertEqual(response.status_code, 200)
            self.assertIn('csrftoken', response.cookies)


class SurveyApiTests(TestCase):
    def setUp(self):
        self.api_url = reverse('surveys_api')

    def _create_survey(self, **overrides):
        defaults = {
            'title': 'Survei Kebiasaan Belajar',
            'link': 'https://forms.gle/contoh123',
            'sender_name': 'Khanza',
            'contact': '@khanza',
            'reward': 'Pulsa Rp5.000',
            'duration_minutes': 10,
            'quota': 50,
            'target_prodi': 'Ilmu Komputer',
            'target_angkatan': '2024',
        }
        defaults.update(overrides)
        return Survey.objects.create(**defaults)

    def test_get_excludes_expired_surveys(self):
        active = self._create_survey(title='Survei Aktif')
        expired = self._create_survey(title='Survei Kadaluarsa')
        Survey.objects.filter(id=expired.id).update(
            created_at=timezone.now() - timedelta(days=SURVEY_ACTIVE_DAYS + 1)
        )

        response = self.client.get(self.api_url)
        self.assertEqual(response.status_code, 200)
        titles = [item['title'] for item in response.json()['surveys']]
        self.assertEqual(titles, [active.title])

    def test_get_search_and_filters(self):
        self._create_survey(
            title='Skripsi AI',
            sender_name='Dimas',
            target_prodi='Ilmu Komputer',
            target_angkatan='2024',
        )
        self._create_survey(
            title='Kebiasaan Tidur',
            sender_name='Rani',
            target_prodi='',
            target_angkatan='',
        )
        self._create_survey(
            title='Evaluasi SCELE',
            sender_name='Bima',
            target_prodi='Sistem Informasi',
            target_angkatan='2023',
        )

        # Search by title or sender_name
        res_q = self.client.get(self.api_url, {'q': 'dimas'})
        self.assertEqual([s['title'] for s in res_q.json()['surveys']], ['Skripsi AI'])

        # Filter by prodi includes matching prodi + empty (all prodi)
        res_prodi = self.client.get(self.api_url, {'prodi': 'Ilmu Komputer'})
        self.assertEqual(
            {s['title'] for s in res_prodi.json()['surveys']},
            {'Skripsi AI', 'Kebiasaan Tidur'},
        )

        # Filter by angkatan includes matching angkatan + empty (all angkatan)
        res_angkatan = self.client.get(self.api_url, {'angkatan': '2023'})
        self.assertEqual(
            {s['title'] for s in res_angkatan.json()['surveys']},
            {'Evaluasi SCELE', 'Kebiasaan Tidur'},
        )

    def test_post_creates_survey_with_defaults(self):
        payload = {
            'title': 'Survei Transportasi',
            'link': 'https://forms.gle/transport',
            'sender_name': 'Laras',
            'contact': '@laras',
        }
        response = self.client.post(
            self.api_url,
            data=json.dumps(payload),
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 201)
        data = response.json()
        self.assertEqual(data['duration_minutes'], 10)
        self.assertEqual(data['quota'], 50)
        self.assertEqual(Survey.objects.count(), 1)

    def test_post_validation_errors(self):
        # Missing required fields
        res_missing = self.client.post(
            self.api_url,
            data=json.dumps({'title': 'Hanya Judul'}),
            content_type='application/json',
        )
        self.assertEqual(res_missing.status_code, 400)

        # Invalid URL
        res_url = self.client.post(
            self.api_url,
            data=json.dumps({
                'title': 'Judul',
                'link': 'bukan-url',
                'sender_name': 'Ashraf',
                'contact': '@ashraf',
            }),
            content_type='application/json',
        )
        self.assertEqual(res_url.status_code, 400)

        # Invalid numeric fields
        res_num = self.client.post(
            self.api_url,
            data=json.dumps({
                'title': 'Judul',
                'link': 'https://forms.gle/ok',
                'sender_name': 'Ashraf',
                'contact': '@ashraf',
                'duration_minutes': 0,
                'quota': True,
            }),
            content_type='application/json',
        )
        self.assertEqual(res_num.status_code, 400)

    def test_post_enforces_csrf(self):
        csrf_client = Client(enforce_csrf_checks=True)
        payload = json.dumps({
            'title': 'Survei CSRF',
            'link': 'https://forms.gle/csrf',
            'sender_name': 'Ashraf',
            'contact': '@ashraf',
        })

        # Without CSRF token -> 403
        res_forbidden = csrf_client.post(
            self.api_url,
            data=payload,
            content_type='application/json',
        )
        self.assertEqual(res_forbidden.status_code, 403)

        # Fetch page to obtain csrftoken cookie, then POST with X-CSRFToken -> 201
        page_res = csrf_client.get(reverse('home'))
        token = page_res.cookies['csrftoken'].value
        res_ok = csrf_client.post(
            self.api_url,
            data=payload,
            content_type='application/json',
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(res_ok.status_code, 201)
