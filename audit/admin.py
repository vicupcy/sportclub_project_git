from django.contrib import admin

from .models import ChangeLog


@admin.register(ChangeLog)
class ChangeLogAdmin(admin.ModelAdmin):
    list_display = ('content_type', 'object_id', 'action', 'summary', 'changed_by', 'changed_at')
    list_filter = ('content_type', 'action')
    search_fields = ('summary', 'changed_by__username')
    readonly_fields = ('content_type', 'object_id', 'action', 'summary', 'snapshot', 'changed_by', 'changed_at')

    def has_add_permission(self, request):
        return False  # журнал только читается — записи создаёт приложение
