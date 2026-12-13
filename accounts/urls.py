from django.contrib.auth import views as auth_views
from django.urls import path

from . import views
from .forms import StyledAuthForm

app_name = 'accounts'
urlpatterns = [
    path('register/', views.RegisterView.as_view(), name='register'),
    path('login/', auth_views.LoginView.as_view(template_name='accounts/login.html', authentication_form=StyledAuthForm), name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    path('cabinet/', views.dashboard, name='dashboard'),
    path('profile/', views.ProfileUpdateView.as_view(), name='profile'),
    path('clients/', views.ClientListView.as_view(), name='clients'),
]
