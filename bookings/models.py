from django.conf import settings
from django.db import models
from django.db.models import Q

from memberships.models import Membership
from schedule.models import Session


class Booking(models.Model):
    """Запись клиента на занятие."""
    BOOKED, ATTENDED, MISSED, CANCELLED = 'booked', 'attended', 'missed', 'cancelled'
    STATUS_CHOICES = [(BOOKED, 'Записан'), (ATTENDED, 'Посетил'), (MISSED, 'Пропустил'),
                      (CANCELLED, 'Отменена')]

    client = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='bookings',
                               verbose_name='Клиент')
    session = models.ForeignKey(Session, on_delete=models.CASCADE, related_name='bookings',
                                verbose_name='Занятие')
    membership = models.ForeignKey(Membership, on_delete=models.PROTECT, related_name='bookings',
                                   verbose_name='Абонемент')
    status = models.CharField('Статус', max_length=10, choices=STATUS_CHOICES, default=BOOKED)
    created_at = models.DateTimeField('Создана', auto_now_add=True)

    class Meta:
        verbose_name = 'Запись'
        verbose_name_plural = 'Записи'
        ordering = ['-session__start']
        constraints = [
            # один клиент — одна действующая запись на занятие
            models.UniqueConstraint(fields=['client', 'session'], condition=~Q(status='cancelled'),
                                    name='unique_active_booking'),
        ]

    def __str__(self):
        return f'{self.client} → {self.session}'


class Attendance(models.Model):
    """Отметка посещаемости, выставленная тренером."""
    booking = models.OneToOneField(Booking, on_delete=models.CASCADE, related_name='attendance')
    present = models.BooleanField('Присутствовал')
    marked_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True,
                                  related_name='marked_attendance')
    marked_at = models.DateTimeField(auto_now=True)
    note = models.CharField('Комментарий', max_length=200, blank=True)

    class Meta:
        verbose_name = 'Посещаемость'
        verbose_name_plural = 'Посещаемость'

    def __str__(self):
        return f'{self.booking}: {"был" if self.present else "не был"}'


class BookingStatusHistory(models.Model):
    """История смены статусов записи."""
    booking = models.ForeignKey(Booking, on_delete=models.CASCADE, related_name='history')
    old_status = models.CharField(max_length=10, choices=Booking.STATUS_CHOICES, blank=True)
    new_status = models.CharField(max_length=10, choices=Booking.STATUS_CHOICES)
    changed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    changed_at = models.DateTimeField(auto_now_add=True)
    comment = models.CharField(max_length=200, blank=True)

    class Meta:
        verbose_name = 'История статуса записи'
        verbose_name_plural = 'История статусов записей'
        ordering = ['-changed_at', '-id']

    def __str__(self):
        return f'{self.booking_id}: {self.old_status} → {self.new_status}'
