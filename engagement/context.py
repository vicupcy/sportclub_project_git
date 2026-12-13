def notifications(request):
    """Число непрочитанных уведомлений для значка в шапке ({{ unread_count }})."""
    user = getattr(request, 'user', None)
    if user is None or not user.is_authenticated:
        return {'unread_count': 0}
    return {'unread_count': user.notifications.filter(is_read=False).count()}
