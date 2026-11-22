from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend
from django.db.models import Q


class EmailOrUsernameBackend(ModelBackend):
    def authenticate(self, request, username=None, password=None, **kwargs):
        login_identifier = kwargs.get('login_identifier') or username or kwargs.get('email')
        if not login_identifier or not password:
            return None
        UserModel = get_user_model()
        try:
            user = UserModel.objects.get(Q(username__iexact=login_identifier) | Q(email__iexact=login_identifier))
        except UserModel.DoesNotExist:
            UserModel().set_password(password)
            return None
        except UserModel.MultipleObjectsReturned:
            return None
        if user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None
