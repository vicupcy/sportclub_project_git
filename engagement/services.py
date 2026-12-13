"""Бизнес-логика отзывов, избранного и уведомлений."""
from django.db import transaction

from bookings.models import Booking
from bookings.services import BookingError

from .models import Favorite, Notification, Review


def notify(user, text, link=''):
    """Создать уведомление одному пользователю."""
    return Notification.objects.create(user=user, text=text[:250], link=link)


def notify_many(users, text, link=''):
    """Создать одинаковое уведомление нескольким пользователям одним запросом (bulk_create)."""
    Notification.objects.bulk_create([Notification(user=u, text=text[:250], link=link) for u in users])


@transaction.atomic
def leave_review(booking, user, rating, comment=''):
    """Оставить отзыв: только автор записи, только после посещения, один отзыв на запись."""
    if booking.client_id != user.id:
        raise BookingError('Можно оставить отзыв только по своему занятию.')
    if booking.status != Booking.ATTENDED:
        raise BookingError('Отзыв доступен только после посещения занятия.')
    if Review.objects.filter(booking=booking).exists():
        raise BookingError('Вы уже оставили отзыв по этому занятию.')
    if not 1 <= int(rating) <= 5:
        raise BookingError('Оценка должна быть от 1 до 5.')
    review = Review.objects.create(booking=booking, trainer=booking.session.trainer, author=user,
                                   rating=rating, comment=comment)
    notify(booking.session.trainer.user, f'Новый отзыв ({rating}/5) о ваших занятиях.',
           link=review.trainer.get_absolute_url())
    return review


def toggle_favorite(user, trainer):
    """Добавить тренера в избранное или убрать. Возвращает True, если теперь в избранном."""
    fav, created = Favorite.objects.get_or_create(user=user, trainer=trainer)
    if not created:
        fav.delete()
    return created


def notify_favorite_fans(session):
    """Новое занятие любимого тренера — уведомить клиентов, добавивших его в избранное."""
    fans = [f.user for f in Favorite.objects.filter(trainer=session.trainer).select_related('user')]
    if fans:
        from django.urls import reverse
        notify_many(fans, f'Новое занятие у {session.trainer}: {session.workout_type}.',
                    link=reverse('schedule:session_detail', args=[session.pk]))
