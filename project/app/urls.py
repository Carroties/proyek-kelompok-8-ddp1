from django.urls import path
from . import views

urlpatterns = [
    path('', views.surveys_page, name='home'),
    path('survei/', views.surveys_page, name='surveys_page'),
    path('masuk/', views.login_page, name='login_page'),
    path('daftar/', views.register_page, name='register_page'),
    path('keluar/', views.logout_view, name='logout_view'),
    path('profil/', views.profile_page, name='profile_page'),
    path('api/surveys/', views.surveys_api, name='surveys_api'),
    path('api/surveys/estimate/', views.estimate_api, name='estimate_api'),
    path('api/surveys/<int:survey_id>/klaim/', views.claim_api, name='claim_api'),
]
