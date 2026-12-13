"""Запись истории изменений. Вызывается из представлений и сервисов после операции."""
import json

from django.contrib.contenttypes.models import ContentType
from django.core import serializers

from .models import ChangeLog


def snapshot_of(obj):
    """Словарь {поле: значение} для объекта (включая ManyToMany как списки pk)."""
    data = json.loads(serializers.serialize('json', [obj]))[0]['fields']
    return data


def record(obj, action, by=None, summary=''):
    """Сохраняет снимок состояния объекта в журнал."""
    return ChangeLog.objects.create(
        content_type=ContentType.objects.get_for_model(obj), object_id=obj.pk, action=action,
        summary=summary, snapshot=snapshot_of(obj), changed_by=by if getattr(by, 'pk', None) else None)


def history_for(obj):
    """Все записи журнала для объекта — от новых к старым."""
    return ChangeLog.objects.filter(content_type=ContentType.objects.get_for_model(obj), object_id=obj.pk)
