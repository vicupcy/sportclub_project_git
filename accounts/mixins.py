from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.core.exceptions import PermissionDenied

from .models import Profile, get_role


class RoleRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Доступ только для перечисленных ролей (суперпользователь = менеджер)."""
    allowed_roles = ()

    def test_func(self):
        return get_role(self.request.user) in self.allowed_roles

    def handle_no_permission(self):
        if self.request.user.is_authenticated:
            raise PermissionDenied('Недостаточно прав для этого действия.')
        return super().handle_no_permission()


class ManagerRequiredMixin(RoleRequiredMixin):
    allowed_roles = (Profile.ROLE_MANAGER,)


class ClientRequiredMixin(RoleRequiredMixin):
    allowed_roles = (Profile.ROLE_CLIENT,)


class TrainerOrManagerMixin(RoleRequiredMixin):
    allowed_roles = (Profile.ROLE_TRAINER, Profile.ROLE_MANAGER)
