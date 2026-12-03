from django.urls import path
from . import views

app_name = 'practice'

urlpatterns = [
    path('', views.practice_generator_view, name='generator'),
    path('topics/', views.course_topics_options, name='course_topics'),
    path('history/', views.practice_history_view, name='history'),
    path('<int:set_id>/', views.practice_detail_view, name='detail'),
    path('<int:set_id>/toggle-complete/', views.practice_toggle_complete, name='toggle_complete'),
    path('<int:set_id>/delete/', views.practice_delete, name='delete'),
    path('<int:set_id>/items/<int:item_id>/update/', views.practice_item_update, name='item_update'),
]
