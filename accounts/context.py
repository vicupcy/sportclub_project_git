from .models import get_role

# Префикс имени URL -> раздел меню (для подсветки активного пункта)
_SECTIONS = [
    ('schedule:session', 'sessions'), ('schedule:type', 'types'), ('schedule:trainer', 'trainers'),
    ('memberships:plan', 'plans'), ('memberships:buy', 'plans'), ('memberships:my', 'my_memberships'),
    ('memberships:all', 'sales'), ('memberships:cancel', 'sales'),
    ('bookings:my', 'my_bookings'), ('bookings:history', 'history'),
    ('engagement:favorite', 'favorites'), ('engagement:notif', 'notifications'), ('engagement:read', 'notifications'),
    ('audit:', 'audit'), ('accounts:clients', 'clients'), ('accounts:dashboard', 'cabinet'), ('accounts:profile', 'cabinet'), ('reports:', 'reports'),
]


def role(request):
    """Роль пользователя ({{ role }}) и активный раздел меню ({{ nav }})."""
    match = getattr(request, 'resolver_match', None)
    name = match.view_name if match else ''
    nav = next((s for prefix, s in _SECTIONS if name.startswith(prefix)), '')
    return {'role': get_role(request.user), 'nav': nav}
