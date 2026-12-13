from django.urls import path, register_converter

from sportclub.converters import FourDigitYearConverter

from . import views

# регистрируем свой конвертер: в path() его можно использовать как <yyyy:year>
register_converter(FourDigitYearConverter, 'yyyy')

app_name = 'reports'
urlpatterns = [
    path('', views.ReportView.as_view(), name='dashboard'),
    path('year/', views.CurrentYearRedirectView.as_view(), name='year_current'),
    path('year/<yyyy:year>/', views.YearReportView.as_view(), name='year'),
]
