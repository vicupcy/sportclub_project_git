"""Обработчики ошибок (тема 1.7 презентации): 400, 403, 404, 500.

Подключаются в sportclub/urls.py через handler400/403/404/500 и срабатывают при DEBUG=False.
"""
from django.shortcuts import render


def error_400(request, exception=None):
    return render(request, '400.html', status=400)


def error_403(request, exception=None):
    return render(request, '403.html', {'exception': exception}, status=403)


def error_404(request, exception=None):
    return render(request, '404.html', status=404)


def error_500(request):
    return render(request, '500.html', status=500)
