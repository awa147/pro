from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register(r'categories', views.EventCategoryViewSet)
router.register(r'', views.EventViewSet, basename='event')

urlpatterns = [
    path('', include(router.urls)),
    path('my/registrations/', views.EventRegistrationViewSet.as_view({
        'get': 'list',
        'post': 'create'
    }), name='my-registrations'),
    path('my/registrations/upcoming/', views.EventRegistrationViewSet.as_view({
        'get': 'upcoming'
    }), name='my-upcoming-registrations'),
    path('my/feedback/', views.EventFeedbackViewSet.as_view({
        'get': 'list'
    }), name='my-feedback'),
]