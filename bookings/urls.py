from django.urls import path

from . import views

app_name = 'bookings'
urlpatterns = [
    path('my/', views.MyBookingsView.as_view(), name='my'),
    path('<int:pk>/', views.BookingDetailView.as_view(), name='detail'),
    path('book/<int:pk>/', views.BookView.as_view(), name='book'),
    path('<int:pk>/cancel/', views.CancelBookingView.as_view(), name='cancel'),
    path('attendance/<int:pk>/', views.AttendanceView.as_view(), name='attendance'),
    path('history/', views.HistoryListView.as_view(), name='history'),
]
