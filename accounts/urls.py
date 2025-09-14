from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register(r'users', views.UserViewSet, basename='user')
router.register(r'profiles', views.UserProfileViewSet, basename='profile')
router.register(r'organizations', views.OrganizationViewSet, basename='organization')
router.register(r'memberships', views.OrganizationMembershipViewSet, basename='membership')

urlpatterns = [
    path('', include(router.urls)),
    path('auth/', views.AuthViewSet.as_view({
        'post': 'register'
    }), name='auth-register'),
    path('auth/login/', views.AuthViewSet.as_view({
        'post': 'login'
    }), name='auth-login'),
    path('auth/logout/', views.AuthViewSet.as_view({
        'post': 'logout'
    }), name='auth-logout'),
    path('auth/refresh/', views.AuthViewSet.as_view({
        'post': 'refresh'
    }), name='auth-refresh'),
]