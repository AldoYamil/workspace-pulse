import jwt
from jwt import PyJWKClient
from django.conf import settings
from django.contrib.auth.models import Group, User
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed
from api.models.usuario_model import Usuario

jwks_client = PyJWKClient(settings.SUPABASE_JWKS_URL)

ROLES = ('administrador', 'gerente_rh', 'asistente_rh', 'usuario')
ROL_POR_DEFECTO = 'usuario'


class SupabaseAuthentication(BaseAuthentication):
    def authenticate(self, request):
        auth_header = request.headers.get('Authorization')

        if not auth_header or not auth_header.startswith('Bearer '):
            return None

        token = auth_header.split(' ', 1)[1]

        try:
            signing_key = jwks_client.get_signing_key_from_jwt(token)

            payload = jwt.decode(
                token,
                signing_key.key,
                algorithms=['RS256', 'ES256'],
                audience='authenticated',
                leeway=5,
                options={'require': ['exp', 'sub']},
            )

        except jwt.ExpiredSignatureError:
            raise AuthenticationFailed('El token de Supabase ha expirado.')

        except jwt.PyJWKClientError:
            raise AuthenticationFailed('No se pudo obtener la clave pública de Supabase.')

        except jwt.PyJWTError as e:
            print(f"Error validando JWT: {type(e).__name__}: {e}")
            raise AuthenticationFailed('Token de Supabase inválido.')

        supabase_uid = payload.get('sub')
        email = (payload.get('email') or '').strip().lower()

        if not supabase_uid:
            raise AuthenticationFailed('El token no contiene un usuario.')

        user, _ = User.objects.get_or_create(
            username=supabase_uid,
            defaults={'email': email},
        )

        if email and user.email != email:
            user.email = email
            user.save(update_fields=['email'])

        perfil = Usuario.objects.filter(email__iexact=email).first() if email else None
        user.usuario = perfil

        if perfil and perfil.rol:
            rol_bd = perfil.rol.strip().lower()
            rol = rol_bd if rol_bd in ROLES else ROL_POR_DEFECTO
        else:
            grupo_actual = user.groups.filter(name__in=ROLES).first()
            rol = grupo_actual.name if grupo_actual else ROL_POR_DEFECTO

        grupos_otros = user.groups.filter(name__in=ROLES).exclude(name=rol)
        if grupos_otros.exists():
            user.groups.remove(*grupos_otros)

        if not user.groups.filter(name=rol).exists():
            grupo, _ = Group.objects.get_or_create(name=rol)
            user.groups.add(grupo)

        user.rol = rol

        return (user, token)