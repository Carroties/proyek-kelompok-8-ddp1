import json
from datetime import timedelta

from django.contrib.auth.models import User
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from .models import SURVEY_ACTIVE_DAYS, Dana, Kas, Klaim, Survey


class AccountAndProfileTests(TestCase):
    def test_register_login_profile_with_saldo_poin(self):
        res = self.client.post(
            reverse('register_page'),
            {
                'username': 'ashraf',
                'full_name': 'Ashraf Abdullah',
                'email': 'ashraf@ui.ac.id',
                'password': 'password123',
                'password_confirm': 'password123',
            },
        )
        self.assertRedirects(res, reverse('home'))
        user = User.objects.get(username='ashraf')

        survey = Survey.objects.create(
            title='Survei Tes',
            link='https://forms.gle/tes',
            sender_name='Khanza',
            contact='@khanza',
        )
        Klaim.objects.create(
            user=user,
            survey=survey,
            poin=700,
            berhasil_at=timezone.now(),
        )

        profile_res = self.client.get(reverse('profile_page'))
        self.assertEqual(profile_res.status_code, 200)
        self.assertEqual(profile_res.context['poin'], 700)
        self.assertContains(profile_res, '700 poin')

        logout_res = self.client.post(reverse('logout_view'))
        self.assertRedirects(logout_res, reverse('home'))

        login_res = self.client.post(
            reverse('login_page'),
            {'username': 'ashraf', 'password': 'password123'},
        )
        self.assertRedirects(login_res, reverse('home'))


class SurveyPageTests(TestCase):
    def test_home_and_survei_routes_render_and_set_csrf_cookie(self):
        for route_name in ('home', 'surveys_page'):
            response = self.client.get(reverse(route_name))
            self.assertEqual(response.status_code, 200)
            self.assertIn('csrftoken', response.cookies)


class SurveyApiTests(TestCase):
    def setUp(self):
        self.api_url = reverse('surveys_api')
        self.estimate_url = reverse('estimate_api')
        self.user = User.objects.create_user(
            username='peneliti',
            password='password123',
            first_name='Khanza',
        )

    def _valid_payload(self, **overrides):
        payload = {
            'title': 'Survei Kebiasaan Belajar',
            'link': 'https://forms.gle/contoh123',
            'sender_name': 'Khanza',
            'contact': '@khanza',
            'completion_code': 'FASILKOM2026',
            'deadline_days': 7,
            'q_pilihan': 10,
            'q_skala': 0,
            'q_grid': 0,
            'q_singkat': 0,
            'q_esai': 0,
            'quota': 100,
            'target_prodi': 'Ilmu Komputer',
            'target_angkatan': '2024',
            'reward': 'Pulsa Rp5.000',
        }
        payload.update(overrides)
        return payload

    def test_post_requires_login_and_creates_survey_and_dana(self):
        payload = self._valid_payload()
        anon_res = self.client.post(
            self.api_url,
            data=json.dumps(payload),
            content_type='application/json',
        )
        self.assertEqual(anon_res.status_code, 401)

        self.client.force_login(self.user)
        res = self.client.post(
            self.api_url,
            data=json.dumps(payload),
            content_type='application/json',
        )
        self.assertEqual(res.status_code, 201)
        data = res.json()
        self.assertNotIn('completion_code', data)
        self.assertEqual(data['estimasi'], '1-5')
        self.assertEqual(data['poin_dasar'], 350)
        self.assertEqual(data['bonus'], 0)
        self.assertFalse(data['push_aktif'])

        survey = Survey.objects.get(id=data['id'])
        self.assertEqual(survey.owner, self.user)
        self.assertEqual(survey.completion_code, 'FASILKOM2026')
        self.assertIsNotNone(survey.deadline)
        self.assertEqual(survey.dana.harga, 50_000)
        self.assertEqual(Kas.ambil().saldo, 110_000)

    def test_post_rejects_deadline_under_7_days(self):
        self.client.force_login(self.user)
        res = self.client.post(
            self.api_url,
            data=json.dumps(self._valid_payload(deadline_days=5)),
            content_type='application/json',
        )
        self.assertEqual(res.status_code, 400)

    def test_get_sorts_pushed_surveys_first_and_hides_finished(self):
        self.client.force_login(self.user)
        res_normal = self.client.post(
            self.api_url,
            data=json.dumps(self._valid_payload(title='Survei Normal')),
            content_type='application/json',
        )
        res_push = self.client.post(
            self.api_url,
            data=json.dumps(self._valid_payload(title='Survei Push')),
            content_type='application/json',
        )
        push_id = res_push.json()['id']
        # Simulasikan survei masuk jendela push (sisa <= 5 hari, terisi 0)
        Survey.objects.filter(id=push_id).update(
            deadline=timezone.now() + timedelta(days=2)
        )

        # Survei kadaluarsa tanpa Dana (legacy) juga tetap disembunyikan
        expired = Survey.objects.create(
            title='Survei Lama',
            link='https://forms.gle/lama',
            sender_name='Bima',
            contact='@bima',
        )
        Survey.objects.filter(id=expired.id).update(
            created_at=timezone.now() - timedelta(days=SURVEY_ACTIVE_DAYS + 1)
        )

        list_res = self.client.get(self.api_url)
        self.assertEqual(list_res.status_code, 200)
        items = list_res.json()['surveys']
        self.assertEqual([s['title'] for s in items], ['Survei Push', 'Survei Normal'])
        self.assertTrue(items[0]['push_aktif'])
        self.assertGreater(items[0]['bonus'], 0)
        self.assertFalse(items[1]['push_aktif'])
        self.assertEqual(items[1]['bonus'], 0)

        # Survei yang deadline-nya sudah lewat otomatis selesai & hilang dari daftar aktif
        Survey.objects.filter(id=res_normal.json()['id']).update(
            deadline=timezone.now() - timedelta(hours=1)
        )
        after_res = self.client.get(self.api_url)
        self.assertEqual([s['title'] for s in after_res.json()['surveys']], ['Survei Push'])
        self.assertTrue(Dana.objects.get(survey_id=res_normal.json()['id']).selesai)

    def test_estimate_api(self):
        res = self.client.post(
            self.estimate_url,
            data=json.dumps({'q_pilihan': 15, 'q_skala': 20, 'q_esai': 2}),
            content_type='application/json',
        )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()['estimasi'], '6-10')

    def test_post_enforces_csrf(self):
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.user)
        payload = json.dumps(self._valid_payload())

        res_forbidden = csrf_client.post(
            self.api_url,
            data=payload,
            content_type='application/json',
        )
        self.assertEqual(res_forbidden.status_code, 403)

        page_res = csrf_client.get(reverse('home'))
        token = page_res.cookies['csrftoken'].value
        res_ok = csrf_client.post(
            self.api_url,
            data=payload,
            content_type='application/json',
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(res_ok.status_code, 201)
