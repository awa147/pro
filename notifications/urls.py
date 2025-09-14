from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register(r'notifications', views.NotificationViewSet, basename='notification')
router.register(r'templates', views.NotificationTemplateViewSet, basename='notification-template')
router.register(r'preferences', views.NotificationPreferenceViewSet, basename='notification-preference')
router.register(r'logs', views.NotificationLogViewSet, basename='notification-log')
router.register(r'admin/notifications', views.AdminNotificationViewSet, basename='admin-notification')

urlpatterns = [
    path('', include(router.urls)),
    path('notifications/mark-all-read/', views.NotificationViewSet.as_view({
        'post': 'mark_all_as_read'
    }), name='mark-all-notifications-read'),
    path('notifications/unread-count/', views.NotificationViewSet.as_view({
        'get': 'unread_count'
    }), name='unread-notifications-count'),
    path('notifications/send-bulk/', views.NotificationViewSet.as_view({
        'post': 'send_bulk'
    }), name='send-bulk-notifications'),
    path('admin/notifications/stats/', views.AdminNotificationViewSet.as_view({
        'get': 'stats'
    }), name='admin-notifications-stats'),
]