from django.conf import settings
from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver


class Profile(models.Model):
    """Профиль пользователя. Роль определяет права доступа."""
    ROLE_CLIENT = 'client'
    ROLE_TRAINER = 'trainer'
    ROLE_MANAGER = 'manager'
    ROLE_CHOICES = [
        (ROLE_CLIENT, 'Клиент'),
        (ROLE_TRAINER, 'Тренер'),
        (ROLE_MANAGER, 'Менеджер'),
    ]

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='profile')
    role = models.CharField('Роль', max_length=10, choices=ROLE_CHOICES, default=ROLE_CLIENT)
    phone = models.CharField('Телефон', max_length=20, blank=True)
    birth_date = models.DateField('Дата рождения', null=True, blank=True)
    photo = models.ImageField('Фото', upload_to='profiles/', blank=True)
    notes = models.TextField('Примечания (здоровье, цели)', blank=True)

    class Meta:
        verbose_name = 'Профиль'
        verbose_name_plural = 'Профили'

    def __str__(self):
        return f'{self.user.get_full_name() or self.user.username} ({self.get_role_display()})'


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def create_profile(sender, instance, created, **kwargs):
    if created:
        Profile.objects.get_or_create(
            user=instance,
            defaults={'role': Profile.ROLE_MANAGER if instance.is_superuser else Profile.ROLE_CLIENT},
        )


def get_role(user):
    """Роль пользователя или None для анонима."""
    if not user.is_authenticated:
        return None
    profile, _ = Profile.objects.get_or_create(
        user=user, defaults={'role': Profile.ROLE_MANAGER if user.is_superuser else Profile.ROLE_CLIENT})
    return profile.role
