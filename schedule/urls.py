from django.urls import path

from . import views

app_name = 'schedule'
urlpatterns = [
    path('', views.SessionListView.as_view(), name='session_list'),
    path('new/', views.SessionCreateView.as_view(), name='session_create'),
    path('<int:pk>/', views.SessionDetailView.as_view(), name='session_detail'),
    path('<int:pk>/edit/', views.SessionUpdateView.as_view(), name='session_update'),
    path('<int:pk>/delete/', views.SessionDeleteView.as_view(), name='session_delete'),
    path('<int:pk>/cancel/', views.SessionCancelView.as_view(), name='session_cancel'),

    path('types/', views.WorkoutTypeListView.as_view(), name='type_list'),
    path('types/new/', views.WorkoutTypeCreateView.as_view(), name='type_create'),
    path('types/<int:pk>/edit/', views.WorkoutTypeUpdateView.as_view(), name='type_update'),
    path('types/<int:pk>/delete/', views.WorkoutTypeDeleteView.as_view(), name='type_delete'),

    path('trainers/', views.TrainerListView.as_view(), name='trainer_list'),
    path('trainers/new/', views.TrainerCreateView.as_view(), name='trainer_create'),
    path('trainers/<int:pk>/', views.TrainerDetailView.as_view(), name='trainer_detail'),
    path('trainers/<int:pk>/edit/', views.TrainerUpdateView.as_view(), name='trainer_update'),
    path('trainers/<int:pk>/delete/', views.TrainerDeleteView.as_view(), name='trainer_delete'),
]
