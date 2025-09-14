from rest_framework import permissions

class IsOwnerOrReadOnly(permissions.BasePermission):
    """
    Custom permission to only allow owners of an object to edit it.
    """
    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True
        return obj.user == request.user

class IsOrganizer(permissions.BasePermission):
    """
    Custom permission to only allow event organizers.
    """
    def has_permission(self, request, view):
        return request.user.is_authenticated and (
            request.user.role == 'organizer' or request.user.is_organizer
        )

class IsOrganizationAdmin(permissions.BasePermission):
    """
    Custom permission to only allow organization admins.
    """
    def has_object_permission(self, request, view, obj):
        return request.user in obj.admins.all()