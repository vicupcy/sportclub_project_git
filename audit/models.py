from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.core.serializers.json import DjangoJSONEncoder
from django.db import models


class ChangeLog(models.Model):
    """Журнал изменений: снимок (snapshot) состояния объекта после каждой операции.

    GenericForeignKey позволяет хранить историю любой модели (занятие, тариф, абонемент)
    в одной таблице. По цепочке снимков можно увидеть предыдущие состояния объекта.
    """
    CREATED, UPDATED, STATUS, CANCELLED = 'created', 'updated', 'status', 'cancelled'
    ACTION_CHOICES = [(CREATED, 'Создание'), (UPDATED, 'Изменение'), (STATUS, 'Смена статуса'),
                      (CANCELLED, 'Отмена')]

    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE, verbose_name='Тип объекта')
    object_id = models.PositiveBigIntegerField('ID объекта')
    obj = GenericForeignKey('content_type', 'object_id')
    action = models.CharField('Операция', max_length=10, choices=ACTION_CHOICES)
    summary = models.CharField('Описание', max_length=250, blank=True)
    snapshot = models.JSONField('Снимок состояния', encoder=DjangoJSONEncoder, default=dict)
    changed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                   related_name='changes', verbose_name='Кто изменил')
    changed_at = models.DateTimeField('Когда', auto_now_add=True)

    class Meta:
        verbose_name = 'Запись журнала'
        verbose_name_plural = 'Журнал изменений'
        ordering = ['-changed_at', '-id']
        indexes = [models.Index(fields=['content_type', 'object_id'])]

    def __str__(self):
        return f'{self.content_type.model} #{self.object_id}: {self.get_action_display()}'

    @property
    def model_title(self):
        """Читаемое название типа объекта (в DTL нельзя обращаться к _meta, поэтому свойство)."""
        model = self.content_type.model_class()
        return str(model._meta.verbose_name).capitalize() if model else self.content_type.model

    def previous(self):
        """Предыдущий снимок этого же объекта (или None)."""
        return (ChangeLog.objects.filter(content_type_id=self.content_type_id, object_id=self.object_id,
                                         id__lt=self.id).order_by('-id').first())

    def diff(self):
        """Список (поле, было, стало) — что изменилось по сравнению с предыдущим снимком."""
        prev = self.previous()
        old = prev.snapshot if prev else {}
        rows = []
        for key, new in self.snapshot.items():
            before = old.get(key)
            if prev is None or before != new:
                rows.append((key, '—' if prev is None else before, new))
        return rows
