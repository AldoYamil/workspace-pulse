import os
import requests
import re
from rest_framework import serializers
from api.models.usuario_model import Usuario
from .empresa_serializer import DetailEmpresaSerializer
from .centro_trabajo_serializer import DetailCentroTrabajoSerializer

EMAIL_REGEX = r'^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$'

ROLES_PERMITIDOS = ["administrador", "gerente_rh", "asistente_rh", "usuario"]


## CRUD USUARIO

## CREATE
class CreateUsuarioSerializer(serializers.ModelSerializer):
    nombre = serializers.CharField(
        max_length=150,
        min_length=2,
        style={"input_type": "text"}
    )
    email = serializers.EmailField(
        style={"input_type": "email"}
    )
    password_hash = serializers.CharField(
        write_only=True,
        min_length=8,
        style={"input_type": "password"}
    )
    rol = serializers.CharField(
        max_length=50,
        style={"input_type": "text"}
    )
    activo = serializers.BooleanField(default=True, required=False)

    class Meta:
        model = Usuario
        fields = [
            "id",
            "nombre",
            "email",
            "password_hash",
            "rol",
            "activo",
            "empresa",
            "centro_trabajo",
        ]
        read_only_fields = ("id",)
        extra_kwargs = {
            "empresa": {"required": False, "allow_null": True},
        }

    def validate_nombre(self, value):
        nombre_limpio = value.strip()
        if not nombre_limpio:
            raise serializers.ValidationError("El nombre del usuario no puede estar vacío.")
        return nombre_limpio

    def validate_email(self, value):
        email_limpio = value.strip().lower()
        if not re.match(EMAIL_REGEX, email_limpio):
            raise serializers.ValidationError("El correo electrónico no tiene un formato válido.")

        if Usuario.objects.filter(email__iexact=email_limpio).exists():
            raise serializers.ValidationError("Email already exists")

        return email_limpio

    def validate_rol(self, value):
        rol_limpio = value.strip().lower()
        if rol_limpio not in ROLES_PERMITIDOS:
            raise serializers.ValidationError(
                f"Rol no válido. Los roles permitidos son: {', '.join(ROLES_PERMITIDOS)}"
            )
        return rol_limpio

    def validate(self, attrs):
        centro_trabajo = attrs.get("centro_trabajo")

        if centro_trabajo:
            attrs["empresa"] = centro_trabajo.empresa
        elif not attrs.get("empresa"):
            request = self.context.get("request")
            perfil = getattr(request.user, "usuario", None) if request else None
            if perfil and getattr(perfil, "empresa", None):
                attrs["empresa"] = perfil.empresa

        return attrs

    def create(self, validated_data):
        email = validated_data["email"]
        password_plana = validated_data["password_hash"]
        nombre = validated_data.get("nombre", "")
        rol = validated_data.get("rol", "usuario")

        supabase_url = os.environ.get("SUPABASE_URL", "").rstrip("/")
        service_key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")

        if not supabase_url or not service_key:
            raise serializers.ValidationError({
                "email": "Falta configurar SUPABASE_URL o SUPABASE_SERVICE_ROLE_KEY en el servidor."
            })

        resp = requests.post(
            f"{supabase_url}/auth/v1/admin/users",
            headers={
                "apikey": service_key,
                "Authorization": f"Bearer {service_key}",
                "Content-Type": "application/json",
            },
            json={
                "email": email,
                "password": password_plana,
                "email_confirm": True,
                "user_metadata": {
                    "nombre": nombre,
                    "rol": rol,
                },
            },
            timeout=10,
        )

        if resp.status_code not in (200, 201):
            try:
                data = resp.json()
                error_msg = data.get("msg") or data.get("message") or data.get("error_description") or resp.text
            except ValueError:
                error_msg = resp.text

            if "already been registered" not in error_msg.lower():
                raise serializers.ValidationError({
                    "email": f"Error al registrar en Supabase Auth ({resp.status_code}): {error_msg}"
                })

        return Usuario.objects.create(**validated_data)


## READ

## List
class ListUsuarioSerializer(serializers.ModelSerializer):
    centro_trabajo = DetailCentroTrabajoSerializer(read_only=True)

    class Meta:
        model = Usuario
        fields = [
            "id",
            "nombre",
            "email",
            "rol",
            "activo",
            "empresa",
            "centro_trabajo",
        ]


## Detail
class DetailUsuarioSerializer(serializers.ModelSerializer):
    empresa = DetailEmpresaSerializer(read_only=True)
    centro_trabajo = DetailCentroTrabajoSerializer(read_only=True)

    class Meta:
        model = Usuario
        fields = [
            "id",
            "nombre",
            "email",
            "rol",
            "activo",
            "empresa",
            "centro_trabajo",
        ]


## UPDATE
class UpdateUsuarioSerializer(serializers.ModelSerializer):
    nombre = serializers.CharField(
        required=False,
        max_length=150,
        min_length=2,
        style={"input_type": "text"}
    )
    email = serializers.EmailField(
        required=False,
        style={"input_type": "email"}
    )
    password_hash = serializers.CharField(
        required=False,
        write_only=True,
        min_length=8,
        style={"input_type": "password"}
    )
    rol = serializers.CharField(
        required=False,
        max_length=50,
        style={"input_type": "text"}
    )
    activo = serializers.BooleanField(required=False)

    class Meta:
        model = Usuario
        fields = [
            "nombre",
            "email",
            "password_hash",
            "rol",
            "activo",
            "empresa",
            "centro_trabajo",
        ]
        extra_kwargs = {
            "empresa": {"required": False, "allow_null": True},
        }

    def validate_nombre(self, value):
        nombre_limpio = value.strip()
        if not nombre_limpio:
            raise serializers.ValidationError("El nombre del usuario no puede estar vacío.")
        return nombre_limpio

    def validate_email(self, value):
        email_limpio = value.strip().lower()
        if not re.match(EMAIL_REGEX, email_limpio):
            raise serializers.ValidationError("El correo electrónico no tiene un formato válido.")

        query = Usuario.objects.filter(email__iexact=email_limpio)
        if self.instance:
            query = query.exclude(pk=self.instance.pk)

        if query.exists():
            raise serializers.ValidationError("Email already exists")

        return email_limpio

    def validate_rol(self, value):
        rol_limpio = value.strip().lower()
        if rol_limpio not in ROLES_PERMITIDOS:
            raise serializers.ValidationError(
                f"Rol no válido. Los roles permitidos son: {', '.join(ROLES_PERMITIDOS)}"
            )
        return rol_limpio

    def validate(self, attrs):
        centro_trabajo = attrs.get(
            "centro_trabajo",
            self.instance.centro_trabajo if self.instance else None,
        )

        if centro_trabajo:
            attrs["empresa"] = centro_trabajo.empresa

        return attrs


## DELETE
class DeleteUsuarioSerializer(serializers.ModelSerializer):
    class Meta:
        model = Usuario
        fields = ["id", "nombre", "email"]
        read_only_fields = ("id", "nombre", "email")