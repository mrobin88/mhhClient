from django.urls import path

from . import views

urlpatterns = [
    path('card/', views.card, name='client-card'),
    path('card/<str:code>/mhh-card.pkpass', views.card_apple, name='client-card-apple'),
    path('kiosk/check-in/scan/', views.barcode_check_in, name='kiosk-check-in-scan'),
    path('staff/clients/<int:pk>/barcode/', views.staff_client_barcode, name='staff-client-barcode'),
    path('staff/clients/<int:pk>/visits/', views.staff_client_visits, name='staff-client-visits'),
]
