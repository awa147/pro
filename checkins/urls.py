from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register(r'checkins', views.CheckInViewSet, basename='checkin')
router.register(r'stations', views.CheckInStationViewSet, basename='checkin-station')
router.register(r'attendance', views.AttendanceRecordViewSet, basename='attendance')
router.register(r'bulk', views.BulkCheckInViewSet, basename='bulk-checkin')

urlpatterns = [
    path('', include(router.urls)),
    path('checkins/event/<int:event_id>/stats/', views.CheckInViewSet.as_view({
        'get': 'event_stats'
    }), name='event-checkin-stats'),
]