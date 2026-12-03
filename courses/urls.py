from django.urls import path
from . import views

app_name = 'courses'

urlpatterns = [
    path('', views.my_courses_list, name='my_courses'),
    path('add/', views.user_course_create, name='user_course_create'),
    path('<int:pk>/edit/', views.user_course_update, name='user_course_update'),
    path('<int:pk>/delete/', views.user_course_delete, name='user_course_delete'),
    path('catalog/<int:pk>/meta/', views.global_course_meta, name='global_course_meta'),
    # Admin-only global catalog management
    path('admin/catalog/', views.global_course_manage, name='global_manage'),
    path('admin/catalog/add/', views.global_course_create, name='global_create'),
    path('admin/catalog/<int:pk>/edit/', views.global_course_update, name='global_update'),
    path('admin/catalog/<int:pk>/delete/', views.global_course_delete, name='global_delete'),
]
