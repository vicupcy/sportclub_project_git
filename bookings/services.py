"""Бизнес-логика записи на занятия. Вся работа с остатком занятий — здесь."""
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import F, Q
from django.utils import timezone

from accounts.models import Profile, get_role


class BookingError(Exception):
    """Нарушение бизнес-правила; текст показывается пользователю."""


def _notify(user, text, booking=None):
    """Уведомление внутри приложения со ссылкой на запись (reverse — тема 1.8 презентации)."""
    from django.urls import reverse
    from engagement.services import notify
    link = reverse('bookings:detail', args=[booking.pk]) if booking else ''
    notify(user, text, link)


def _log(booking, old, new, user, comment=''):
    from .models import BookingStatusHistory
    BookingStatusHistory.objects.create(booking=booking, old_status=old, new_status=new,
                                        changed_by=user, comment=comment)


def find_membership(client, session):
    """Подходящий действующий абонемент (с ближайшим сроком окончания) или None."""
    from memberships.models import Membership
    day = timezone.localtime(session.start).date()
    qs = Membership.active_for(client, on=day).filter(
        Q(plan__workout_types__isnull=True) | Q(plan__workout_types=session.workout_type)).distinct()
    return qs.first()


@transaction.atomic
def book_session(client, session):
    from .models import Booking
    from schedule.models import Session
    session = Session.objects.select_for_update().get(pk=session.pk)
    if get_role(client) != Profile.ROLE_CLIENT:
        raise BookingError('Записываться могут только клиенты.')
    if session.is_cancelled:
        raise BookingError('Занятие отменено.')
    if session.start <= timezone.now():
        raise BookingError('Занятие уже началось или прошло.')
    if Booking.objects.filter(client=client, session=session).exclude(status=Booking.CANCELLED).exists():
        raise BookingError('Вы уже записаны на это занятие.')
    if session.active_bookings.count() >= session.capacity:
        raise BookingError('Свободных мест нет.')
    overlap = Booking.objects.filter(client=client, session__start__lt=session.end,
                                     session__end__gt=session.start).exclude(status=Booking.CANCELLED)
    if overlap.exists():
        raise BookingError('В это время у вас уже есть другое занятие.')
    day_count = Booking.objects.filter(client=client, session__start__date=timezone.localtime(session.start).date(),
                                       status__in=[Booking.BOOKED, Booking.ATTENDED]).count()
    if day_count >= settings.MAX_BOOKINGS_PER_DAY:
        raise BookingError(f'Не более {settings.MAX_BOOKINGS_PER_DAY} занятий в день.')
    membership = find_membership(client, session)
    if membership is None:
        raise BookingError('Нет действующего абонемента с остатком занятий для этого вида тренировки.')

    membership.__class__.objects.filter(pk=membership.pk).update(visits_left=F('visits_left') - 1)
    booking = Booking.objects.create(client=client, session=session, membership=membership)
    _log(booking, '', Booking.BOOKED, client, 'Запись на занятие')
    _notify(client, f'Вы записаны: {session}.', booking)
    _notify(session.trainer.user, f'Новая запись на «{session}»: {client.get_full_name() or client.username}.', booking)
    return booking


@transaction.atomic
def cancel_booking(booking, by, force=False):
    """Отмена записи: клиент — не позднее чем за N часов; менеджер — всегда."""
    from .models import Booking
    from memberships.models import Membership
    booking = Booking.objects.select_for_update().select_related('session').get(pk=booking.pk)
    role = get_role(by)
    if role == Profile.ROLE_CLIENT and booking.client_id != by.id:
        raise BookingError('Это не ваша запись.')
    if role == Profile.ROLE_TRAINER:
        raise BookingError('Тренер не может отменять записи.')
    if booking.status != Booking.BOOKED:
        raise BookingError('Эту запись уже нельзя отменить.')
    deadline = booking.session.start - timedelta(hours=settings.CANCEL_BEFORE_HOURS)
    if role == Profile.ROLE_CLIENT and not force and timezone.now() > deadline:
        raise BookingError(f'Отмена возможна не позднее чем за {settings.CANCEL_BEFORE_HOURS} ч. до начала.')
    Membership.objects.filter(pk=booking.membership_id).update(visits_left=F('visits_left') + 1)
    booking.status = Booking.CANCELLED
    booking.save(update_fields=['status'])
    _log(booking, Booking.BOOKED, Booking.CANCELLED, by, 'Отмена записи, занятие возвращено на абонемент')
    _notify(booking.client, f'Запись на «{booking.session}» отменена, занятие возвращено на абонемент.', booking)
    if by.id != booking.client_id:
        _notify(booking.session.trainer.user, f'Запись клиента на «{booking.session}» отменена.', booking)
    return booking


@transaction.atomic
def cancel_session(session, by):
    """Отмена занятия менеджером: все записи отменяются, занятия возвращаются."""
    from .models import Booking
    n = 0
    for b in session.bookings.filter(status=Booking.BOOKED):
        cancel_booking(b, by, force=True)
        n += 1
    session.is_cancelled = True
    session.save(update_fields=['is_cancelled'])
    from audit.models import ChangeLog
    from audit.services import record
    record(session, ChangeLog.CANCELLED, by, f'Занятие отменено, возвращено записей: {n}')
    return n


@transaction.atomic
def mark_attendance(booking, present, by, note=''):
    from .models import Attendance, Booking
    booking = Booking.objects.select_related('session__trainer').get(pk=booking.pk)
    role = get_role(by)
    if role == Profile.ROLE_TRAINER and booking.session.trainer.user_id != by.id:
        raise BookingError('Можно отмечать посещаемость только на своих занятиях.')
    if role == Profile.ROLE_CLIENT:
        raise BookingError('Недостаточно прав.')
    if booking.status == Booking.CANCELLED:
        raise BookingError('Запись отменена.')
    if booking.session.start > timezone.now():
        raise BookingError('Занятие ещё не началось.')
    new = Booking.ATTENDED if present else Booking.MISSED
    old = booking.status
    if old == new:
        return booking
    booking.status = new
    booking.save(update_fields=['status'])
    Attendance.objects.update_or_create(booking=booking, defaults={'present': present, 'marked_by': by, 'note': note})
    _log(booking, old, new, by, 'Отметка посещаемости')
    _notify(booking.client, f'Посещаемость «{booking.session}»: {booking.get_status_display().lower()}.', booking)
    return booking
