from rest_framework.permissions import BasePermission


class IsJobSeeker(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user.is_authenticated and request.user.role == 'employee')


class IsApprovedHR(BasePermission):
    def has_permission(self, request, view):
        user = request.user
        if not user.is_authenticated or user.role != 'hr' or not user.is_active or not user.is_email_verified:
            return False
        try:
            return bool(user.is_recruiter_verified and user.recruiter_profile.is_approved and user.recruiter_profile.company.is_approved)
        except Exception:
            return False


class IsApprovedHRAccount(BasePermission):
    def has_permission(self, request, view):
        user = request.user
        if not user.is_authenticated or user.role != 'hr' or not user.is_active or not user.is_email_verified:
            return False
        try:
            return bool(user.is_recruiter_verified and user.recruiter_profile.is_approved)
        except Exception:
            return False


class IsPlatformAdmin(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user.is_authenticated and request.user.is_platform_admin)
