"""
Neon Auth JWT authentication for Django REST Framework.

Verifies access tokens issued by Neon Auth (https://neonauth...) against the
Neon Auth JWKS endpoint. On successful verification, gets or creates a Django
User from the token claims (sub / email) so the rest of the app (donor,
hospital, admin roles, admin dashboard, etc.) keeps working unchanged.

This authenticator is *permissive*: if the bearer token is not a Neon Auth JWT
(e.g. it's a legacy Django SimpleJWT token), it returns ``None`` so DRF can
fall back to the next authentication class (``JWTAuthentication``).
"""

import jwt
from django.conf import settings
from django.contrib.auth import get_user_model
from rest_framework import authentication, exceptions

User = get_user_model()

# In-memory JWKS client cache (simple, process-local)
_jwks_client = None


def _get_jwks_client():
    global _jwks_client
    if _jwks_client is None:
        jwks_url = getattr(settings, 'NEON_AUTH_JWKS_URL', None)
        if not jwks_url:
            raise exceptions.AuthenticationFailed('Neon Auth is not configured.')
        _jwks_client = jwt.PyJWKClient(jwks_url)
    return _jwks_client


class NeonAuthJWTAuthentication(authentication.BaseAuthentication):
    """
    Authenticate requests using a Neon Auth JWT in the Authorization header.

    Header format: Authorization: Bearer <neon_auth_jwt>

    Declines (returns None) for non-Neon tokens so Django SimpleJWT can handle
    them instead.
    """

    www_authenticate_realm = 'api'

    def authenticate(self, request):
        header = authentication.get_authorization_header(request).split()
        if not header or header[0].lower() != b'bearer':
            return None

        if len(header) == 1:
            return None
        if len(header) > 2:
            return None

        token = header[1].decode('utf-8')
        return self._verify_neon_token(token)

    def _verify_neon_token(self, token):
        issuer = getattr(settings, 'NEON_AUTH_ISSUER', None)

        try:
            jwks_client = _get_jwks_client()
            signing_key = jwks_client.get_signing_key_from_jwt(token)
            payload = jwt.decode(
                token,
                signing_key.key,
                algorithms=['RS256'],
                issuer=issuer,
                options={'require': ['exp', 'iss', 'sub']},
            )
        except jwt.ExpiredSignatureError:
            # Token is structurally a Neon JWT but expired; decline and let
            # the next authenticator (or none) handle the 401.
            return None
        except jwt.InvalidIssuerError:
            return None
        except jwt.InvalidTokenError:
            # Not a valid JWT at all (or not signed by Neon) — decline so
            # Django SimpleJWT gets a chance.
            return None
        except Exception:
            # JWKS fetch / key errors etc. — decline.
            return None

        sub = payload.get('sub')
        email = payload.get('email') or ''
        if not sub:
            return None

        # Neon Auth user id is the Django username; keep a usable link so
        # donor/hospital/admin profiles and admin dashboard keep working.
        user, created = User.objects.get_or_create(
            username=sub,
            defaults={
                'email': email,
                'first_name': payload.get('given_name') or '',
                'last_name': payload.get('family_name') or '',
                'role': 'donor',
            },
        )
        if created:
            # Neon Auth owns the password; Django never needs it.
            user.set_unusable_password()
            user.save(update_fields=['password'])

        # Sync email / names on every login in case they changed in Neon Auth.
        updated = False
        if email and user.email != email:
            user.email = email
            updated = True
        if payload.get('given_name') and user.first_name != payload.get('given_name'):
            user.first_name = payload.get('given_name')
            updated = True
        if payload.get('family_name') and user.last_name != payload.get('family_name'):
            user.last_name = payload.get('family_name')
            updated = True
        if updated:
            user.save()

        return (user, token)

    def authenticate_header(self, request):
        return 'Bearer realm="%s"' % self.www_authenticate_realm
