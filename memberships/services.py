from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from bookings.services import BookingError

from .models import Membership

MAX_ACTIVE_MEMBERSHIPS = 3


@transaction.atomic
def purchase_membership(client, plan):
    """Покупка абонемента (оплата условная). Возвращает Membership."""
    if not plan.is_active:
        raise BookingError('Этот тариф больше не продаётся.')
    active = Membership.objects.filter(client=client, status=Membership.ACTIVE,
                                       end_date__gte=timezone.localdate()).count()
    if active >= MAX_ACTIVE_MEMBERSHIPS:
        raise BookingError(f'Нельзя иметь больше {MAX_ACTIVE_MEMBERSHIPS} действующих абонементов.')
    today = timezone.localdate()
    membership = Membership.objects.create(
        client=client, plan=plan, start_date=today, end_date=today + timedelta(days=plan.duration_days),
        visits_left=plan.visits_limit, price_paid=plan.price)
    _audit(membership, 'created', client, f'Покупка абонемента «{plan}» за {plan.price} ₽')
    return membership


def _audit(obj, action, by, summary):
    from audit.services import record
    record(obj, action, by, summary)


def expire_memberships():
    """Переводит в статус «Истёк» абонементы с истёкшим сроком ИЛИ с нулевым остатком занятий.

    Раньше условие «остаток = 0» сочеталось с проверкой даты, поэтому полностью использованный
    абонемент оставался «Действует» до конца срока. Теперь достаточно любого из двух условий.
    """
    from django.db.models import Q
    from engagement.services import notify
    today = timezone.localdate()
    expired = list(Membership.objects.filter(status=Membership.ACTIVE)
                   .filter(Q(end_date__lt=today) | Q(visits_left=0)).select_related('plan', 'client'))
    for m in expired:
        m.status = Membership.EXPIRED
        m.save(update_fields=['status'])
        _audit(m, 'status', None, 'Абонемент истёк (срок вышел или занятия закончились)')
        notify(m.client, f'Абонемент «{m.plan}» закончился.')
    return len(expired)
