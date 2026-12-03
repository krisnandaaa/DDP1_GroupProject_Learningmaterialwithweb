from django.urls import path
from . import views

app_name = 'question_bank'

urlpatterns = [
    # Student-facing Question Bank
    path('', views.question_bank_index, name='index'),
    path('course/<int:course_id>/', views.course_question_bank, name='course_detail'),
    path('question/<int:question_id>/', views.question_detail, name='question_detail'),
    # Admin-only management & PDF upload workflow
    path('manage/', views.admin_manage_bank, name='admin_manage'),
    path('manage/upload-pdf/', views.admin_upload_pdf, name='admin_upload_pdf'),
    path('manage/draft/<int:draft_id>/review/', views.admin_review_draft, name='admin_review_draft'),
    path('manage/collections/create/', views.admin_collection_create, name='admin_collection_create'),
    path('manage/collections/<int:collection_id>/', views.admin_collection_detail, name='admin_collection_detail'),
    path('manage/collections/<int:collection_id>/toggle-publish/', views.admin_collection_toggle_publish, name='admin_collection_toggle_publish'),
    path('manage/collections/<int:collection_id>/delete/', views.admin_collection_delete, name='admin_collection_delete'),
    path('manage/collections/<int:collection_id>/questions/add/', views.admin_question_create, name='admin_question_create'),
    path('manage/questions/<int:question_id>/edit/', views.admin_question_edit, name='admin_question_edit'),
    path('manage/questions/<int:question_id>/toggle-publish/', views.admin_question_toggle_publish, name='admin_question_toggle_publish'),
    path('manage/questions/<int:question_id>/delete/', views.admin_question_delete, name='admin_question_delete'),
]
