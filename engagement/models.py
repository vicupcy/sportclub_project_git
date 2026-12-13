from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q

from bookings.models import Booking
from schedule.models import Trainer


class Review(models.Model):
    """Отзыв клиента о тренере по посещённому занятию (рейтинг 1–5 + комментарий)."""
    booking = models.OneToOneField(Booking, on_delete=models.CASCADE, related_name='review',
                                   verbose_name='Запись')
    trainer = models.ForeignKey(Trainer, on_delete=models.CASCADE, related_name='reviews',
                                verbose_name='Тренер')
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='reviews',
                               verbose_name='Автор')
    rating = models.PositiveSmallIntegerField('Оценка', validators=[MinValueValidator(1), MaxValueValidator(5)])
    comment = models.TextField('Комментарий', blank=True, max_length=1000)
    created_at = models.DateTimeField('Создан', auto_now_add=True)

    class Meta:
        verbose_name = 'Отзыв'
        verbose_name_plural = 'Отзывы'
        ordering = ['-created_at']
        constraints = [models.CheckConstraint(check=Q(rating__gte=1, rating__lte=5), name='review_rating_1_5')]

    def __str__(self):
        return f'{self.trainer}: {self.rating}/5 ({self.author})'


class Favorite(models.Model):
    """Избранный тренер клиента."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='favorites',
                             verbose_name='Клиент')
    trainer = models.ForeignKey(Trainer, on_delete=models.CASCADE, related_name='fans', verbose_name='Тренер')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Избранный тренер'
        verbose_name_plural = 'Избранные тренеры'
        ordering = ['-created_at']
        constraints = [models.UniqueConstraint(fields=['user', 'trainer'], name='unique_favorite')]

    def __str__(self):
        return f'{self.user} ♥ {self.trainer}'


class Notification(models.Model):
    """Уведомление внутри приложения."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='notifications',
                             verbose_name='Получатель')
    text = models.CharField('Текст', max_length=250)
    link = models.CharField('Ссылка', max_length=200, blank=True)
    is_read = models.BooleanField('Прочитано', default=False)
    created_at = models.DateTimeField('Создано', auto_now_add=True)

    class Meta:
        verbose_name = 'Уведомление'
        verbose_name_plural = 'Уведомления'
        ordering = ['-created_at', '-id']

    def __str__(self):
        return f'{self.user}: {self.text[:40]}'
