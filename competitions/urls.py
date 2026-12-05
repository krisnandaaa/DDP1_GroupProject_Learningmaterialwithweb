from django.urls import path
from . import views

app_name = 'competitions'

urlpatterns = [
    path('', views.competition_board, name='index'),
    path('post/', views.competition_create, name='competition_create'),
    path('<int:pk>/', views.competition_detail, name='competition_detail'),
    path('<int:pk>/edit/', views.competition_update, name='competition_update'),
    path('<int:pk>/delete/', views.competition_delete, name='competition_delete'),
    path('<int:competition_id>/rooms/new/', views.room_create, name='room_create_for_competition'),
    path('rooms/new/', views.room_create, name='room_create'),
    path('rooms/<int:pk>/', views.room_detail, name='room_detail'),
    path('rooms/<int:pk>/edit/', views.room_update, name='room_update'),
    path('rooms/<int:pk>/delete/', views.room_delete, name='room_delete'),
    path('rooms/<int:pk>/toggle-status/', views.room_toggle_status, name='room_toggle_status'),
    path('rooms/<int:pk>/apply/', views.room_apply, name='room_apply'),
    path('rooms/<int:pk>/leave/', views.room_leave, name='room_leave'),
    path('memberships/<int:pk>/decide/', views.membership_decide, name='membership_decide'),
]
