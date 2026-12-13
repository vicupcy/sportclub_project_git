from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone

from schedule.models import WorkoutType


class MembershipPlan(models.Model):
    """Тариф абонемента."""
    name = models.CharField('Название', max_length=100, unique=True)
    description = models.TextField('Описание', blank=True)
    duration_days = models.PositiveIntegerField('Срок действия, дней', validators=[MinValueValidator(1)])
    visits_limit = models.PositiveIntegerField('Количество занятий', validators=[MinValueValidator(1)])
    price = models.DecimalField('Цена, ₽', max_digits=9, decimal_places=2, validators=[MinValueValidator(0)])
    workout_types = models.ManyToManyField(WorkoutType, blank=True, related_name='plans',
                                           verbose_name='Доступные виды тренировок',
                                           help_text='Если не выбрано — доступны все виды.')
    is_active = models.BooleanField('Доступен для покупки', default=True)

    class Meta:
        verbose_name = 'Тариф'
        verbose_name_plural = 'Тарифы'
        ordering = ['price']

    def __str__(self):
        return self.name

    @property
    def price_per_visit(self):
        return round(self.price / self.visits_limit, 2)


class Membership(models.Model):
    """Купленный клиентом абонемент."""
    ACTIVE, EXPIRED, CANCELLED = 'active', 'expired', 'cancelled'
    STATUS_CHOICES = [(ACTIVE, 'Действует'), (EXPIRED, 'Истёк'), (CANCELLED, 'Аннулирован')]

    client = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='memberships',
                               verbose_name='Клиент')
    plan = models.ForeignKey(MembershipPlan, on_delete=models.PROTECT, related_name='memberships',
                             verbose_name='Тариф')
    start_date = models.DateField('Начало')
    end_date = models.DateField('Окончание')
    visits_left = models.PositiveIntegerField('Осталось занятий')
    price_paid = models.DecimalField('Оплачено, ₽', max_digits=9, decimal_places=2)
    status = models.CharField('Статус', max_length=10, choices=STATUS_CHOICES, default=ACTIVE)
    purchased_at = models.DateTimeField('Куплен', auto_now_add=True)

    class Meta:
        verbose_name = 'Абонемент'
        verbose_name_plural = 'Абонементы'
        ordering = ['-purchased_at']
        constraints = [models.CheckConstraint(check=Q(end_date__gte=models.F('start_date')),
                                              name='membership_dates_valid')]

    def __str__(self):
        return f'{self.plan} — {self.client}'

    @classmethod
    def active_for(cls, user, on=None):
        """Действующие абонементы клиента на дату (по умолчанию сегодня)."""
        on = on or timezone.localdate()
        return (cls.objects.filter(client=user, status=cls.ACTIVE, visits_left__gt=0,
                                   start_date__lte=on, end_date__gte=on)
                .select_related('plan').order_by('end_date'))

    @property
    def is_valid(self):
        today = timezone.localdate()
        return (self.status == self.ACTIVE and self.visits_left > 0
                and self.start_date <= today <= self.end_date)

    @property
    def days_left(self):
        return max((self.end_date - timezone.localdate()).days, 0)
