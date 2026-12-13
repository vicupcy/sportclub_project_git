from django.contrib import admin

from .models import Session, Trainer, WorkoutType


@admin.register(WorkoutType)
class WorkoutTypeAdmin(admin.ModelAdmin):
    list_display = ('name', 'duration_minutes', 'default_capacity')
    search_fields = ('name',)


@admin.register(Trainer)
class TrainerAdmin(admin.ModelAdmin):
    list_display = ('__str__', 'specialization', 'experience_years')
    search_fields = ('user__last_name', 'specialization')
    filter_horizontal = ('workout_types',)


@admin.register(Session)
class SessionAdmin(admin.ModelAdmin):
    list_display = ('workout_type', 'trainer', 'hall', 'start', 'capacity', 'is_cancelled')
    list_filter = ('workout_type', 'trainer', 'is_cancelled', 'hall')
    date_hierarchy = 'start'
    search_fields = ('workout_type__name', 'trainer__user__last_name')
