from django.urls import path
from . import views

urlpatterns = [
    path('get_main/', views.get_sigaa_data)
]