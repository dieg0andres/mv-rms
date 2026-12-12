"""Single-user synthetic workspace behind the private HTTPS proxy only."""

from django.conf import settings
from django.contrib.auth import get_user_model
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed


def private_editor():
    """A dedicated passwordless application identity. Never reuse an administrator."""
    user = get_user_model().objects.filter(
        username=settings.RMS_PRIVATE_EDITOR, is_active=True, is_staff=False,
        is_superuser=False, groups__name="editor",
    ).first()
    if user is None or user.has_usable_password() or user.groups.exclude(name="editor").exists():
        return None
    return user


class PrivateWorkspaceAuthentication(BaseAuthentication):
    def authenticate(self, request):
        # Only the WSGI adapter sets this key after verifying the private proxy.
        # HTTP headers always enter WSGI with the HTTP_ prefix.
        user = request.META.get("rms.private_editor")
        if not settings.RMS_PRIVATE_LOGIN or user is None or user.username != settings.RMS_PRIVATE_EDITOR:
            raise AuthenticationFailed()
        user.rms_private_workspace = True
        return user, None


def is_owner_identity(actor):
    """The reserved workspace account can never be an independent operator."""
    return getattr(actor, "username", None) == settings.RMS_PRIVATE_EDITOR


def is_private_editor(actor):
    return bool(settings.RMS_PRIVATE_LOGIN and getattr(actor, "rms_private_workspace", False)
                and actor.get_username() == settings.RMS_PRIVATE_EDITOR)
