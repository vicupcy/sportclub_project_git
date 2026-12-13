from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Count, F, Q
from django.urls import reverse
from django.utils import timezone


class WorkoutType(models.Model):
    """Вид тренировки: йога, кроссфит, бассейн и т.д."""
    name = models.CharField('Название', max_length=100, unique=True)
    description = models.TextField('Описание', blank=True)
    duration_minutes = models.PositiveIntegerField('Длительность, мин', default=60,
                                                   validators=[MinValueValidator(15)])
    default_capacity = models.PositiveIntegerField('Вместимость по умолчанию', default=15,
                                                   validators=[MinValueValidator(1)])
    image = models.ImageField('Изображение', upload_to='workouts/', blank=True)

    class Meta:
        verbose_name = 'Вид тренировки'
        verbose_name_plural = 'Виды тренировок'
        ordering = ['name']

    def __str__(self):
        return self.name


class Trainer(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='trainer',
                                limit_choices_to={'profile__role': 'trainer'}, verbose_name='Пользователь')
    specialization = models.CharField('Специализация', max_length=150)
    experience_years = models.PositiveSmallIntegerField('Стаж, лет', default=0)
    bio = models.TextField('О тренере', blank=True)
    photo = models.ImageField('Фото', upload_to='trainers/', blank=True)
    workout_types = models.ManyToManyField(WorkoutType, blank=True, related_name='trainers',
                                           verbose_name='Ведёт виды тренировок')

    class Meta:
        verbose_name = 'Тренер'
        verbose_name_plural = 'Тренеры'
        ordering = ['user__last_name']

    def __str__(self):
        return self.user.get_full_name() or self.user.username

    def get_absolute_url(self):
        return reverse('schedule:trainer_detail', args=[self.pk])


class SessionQuerySet(models.QuerySet):
    def with_load(self):
        """Добавляет booked (занято мест) и free (свободно мест)."""
        return self.annotate(
            booked=Count('bookings', filter=~Q(bookings__status='cancelled'), distinct=True),
        ).annotate(free=F('capacity') - F('booked'))

    def upcoming(self):
        return self.filter(start__gte=timezone.now(), is_cancelled=False)


class Session(models.Model):
    """Занятие в расписании."""
    workout_type = models.ForeignKey(WorkoutType, on_delete=models.PROTECT, related_name='sessions',
                                     verbose_name='Вид тренировки')
    trainer = models.ForeignKey(Trainer, on_delete=models.PROTECT, related_name='sessions', verbose_name='Тренер')
    hall = models.CharField('Зал', max_length=60, default='Основной зал')
    start = models.DateTimeField('Начало')
    end = models.DateTimeField('Окончание')
    capacity = models.PositiveIntegerField('Вместимость', validators=[MinValueValidator(1)])
    is_cancelled = models.BooleanField('Отменено', default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = SessionQuerySet.as_manager()

    class Meta:
        verbose_name = 'Занятие'
        verbose_name_plural = 'Занятия'
        ordering = ['start']
        constraints = [
            models.CheckConstraint(check=Q(end__gt=F('start')), name='session_end_after_start'),
        ]

    def __str__(self):
        return f'{self.workout_type} — {timezone.localtime(self.start):%d.%m.%Y %H:%M}'

    def get_absolute_url(self):
        return reverse('schedule:session_detail', args=[self.pk])

    @property
    def is_past(self):
        return self.start < timezone.now()

    @property
    def active_bookings(self):
        return self.bookings.exclude(status='cancelled')

    def clean(self):
        errors = {}
        if self.start and self.end:
            if self.end <= self.start:
                errors['end'] = 'Окончание должно быть позже начала.'
            elif self.end - self.start > timedelta(hours=6):
                errors['end'] = 'Занятие не может длиться больше 6 часов.'
            elif self.trainer_id:
                overlap = Session.objects.filter(trainer_id=self.trainer_id, is_cancelled=False,
                                                 start__lt=self.end, end__gt=self.start).exclude(pk=self.pk)
                if overlap.exists():
                    errors['trainer'] = 'У тренера уже есть занятие в это время.'
            if not errors and self.hall:
                hall_busy = Session.objects.filter(hall__iexact=self.hall, is_cancelled=False,
                                                   start__lt=self.end, end__gt=self.start).exclude(pk=self.pk)
                if hall_busy.exists():
                    errors['hall'] = 'Зал занят в это время.'
        if self.pk and self.capacity:
            booked = self.active_bookings.count()
            if self.capacity < booked:
                errors['capacity'] = f'Уже записано {booked} чел., вместимость не может быть меньше.'
        if self.trainer_id and self.workout_type_id:
            t = self.trainer
            if t.workout_types.exists() and not t.workout_types.filter(pk=self.workout_type_id).exists():
                errors['trainer'] = 'Этот тренер не ведёт выбранный вид тренировки.'
        if errors:
            raise ValidationError(errors)
