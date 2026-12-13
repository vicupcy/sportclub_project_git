from django.contrib import admin

from .models import Attendance, Booking, BookingStatusHistory


class HistoryInline(admin.TabularInline):
    model = BookingStatusHistory
    extra = 0
    readonly_fields = ('old_status', 'new_status', 'changed_by', 'changed_at', 'comment')
    can_delete = False


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = ('client', 'session', 'status', 'created_at')
    list_filter = ('status', 'session__workout_type')
    search_fields = ('client__username', 'client__last_name')
    inlines = [HistoryInline]


@admin.register(Attendance)
class AttendanceAdmin(admin.ModelAdmin):
    list_display = ('booking', 'present', 'marked_by', 'marked_at')
    list_filter = ('present',)


@admin.register(BookingStatusHistory)
class HistoryAdmin(admin.ModelAdmin):
    list_display = ('booking', 'old_status', 'new_status', 'changed_by', 'changed_at')
    list_filter = ('new_status',)
