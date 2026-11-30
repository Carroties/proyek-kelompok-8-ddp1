from django.urls import path
from . import views

urlpatterns = [
    path('api/surveys/', views.surveys_api, name='surveys_api')
]