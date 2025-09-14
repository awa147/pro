from django.contrib import admin
from .models import EventCategory, Event, EventRegistration, EventFeedback, EventImage

@admin.register(EventCategory)
class EventCategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'is_active', 'created_at']
    list_filter = ['is_active']
    search_fields = ['name']

@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ['title', 'organizer', 'event_type', 'start_datetime', 'status', 'is_featured']
    list_filter = ['status', 'event_type', 'is_featured', 'is_public', 'category']
    search_fields = ['title', 'organizer__email', 'venue']
    readonly_fields = ['created_at', 'updated_at', 'approved_at']
    filter_horizontal = ['co_organizers', 'gallery_images']

@admin.register(EventRegistration)
class EventRegistrationAdmin(admin.ModelAdmin):
    list_display = ['event', 'user', 'status', 'registration_date', 'payment_status']
    list_filter = ['status', 'payment_status', 'event']
    search_fields = ['event__title', 'user__email', 'ticket_number']

@admin.register(EventFeedback)
class EventFeedbackAdmin(admin.ModelAdmin):
    list_display = ['event', 'user', 'rating', 'created_at', 'is_anonymous']
    list_filter = ['rating', 'would_recommend']
    search_fields = ['event__title', 'user__email']

@admin.register(EventImage)
class EventImageAdmin(admin.ModelAdmin):
    list_display = ['event', 'caption', 'is_primary', 'uploaded_at']
    list_filter = ['is_primary']