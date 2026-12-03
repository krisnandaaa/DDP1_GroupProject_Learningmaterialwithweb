from django.urls import path
from . import views

app_name = 'grade_tracker'

urlpatterns = [
    path('', views.grade_tracker_index, name='index'),
    path('course/<int:course_id>/', views.course_grade_detail, name='course_detail'),
    path('course/<int:course_id>/target/', views.update_target_score, name='update_target'),
    path('course/<int:course_id>/components/add/', views.add_component, name='add_component'),
    path('course/<int:course_id>/components/<int:component_id>/update/', views.update_component, name='update_component'),
    path('course/<int:course_id>/components/<int:component_id>/delete/', views.delete_component, name='delete_component'),
    path('course/<int:course_id>/what-if/', views.what_if_simulate, name='what_if'),
    path('course/<int:course_id>/scale/', views.update_course_scale, name='update_scale'),
]
