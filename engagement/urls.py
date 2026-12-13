from django.urls import path

from . import views

app_name = 'engagement'
urlpatterns = [
    path('favorites/', views.FavoriteListView.as_view(), name='favorites'),
    path('favorites/toggle/<int:pk>/', views.FavoriteToggleView.as_view(), name='favorite_toggle'),
    path('review/<int:pk>/', views.ReviewCreateView.as_view(), name='review_create'),
    path('notifications/', views.NotificationListView.as_view(), name='notifications'),
    path('notifications/read/', views.NotificationReadView.as_view(), name='read_all'),
    path('notifications/read/<int:pk>/', views.NotificationReadView.as_view(), name='read_one'),
]
