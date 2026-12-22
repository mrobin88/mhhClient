from django.urls import path

from . import views

urlpatterns = [
    path('climb/login/', views.climb_login, name='climb-login'),
    path('climb/logout/', views.climb_logout, name='climb-logout'),
    path('climb/progress/', views.climb_progress, name='climb-progress'),
    path('staff/clients/<int:pk>/climb/', views.staff_client_climb, name='staff-client-climb'),
]
