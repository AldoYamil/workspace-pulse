import os
import requests
from django.apps import apps
from django.contrib.auth.models import Group, User
from django.db import transaction
from rest_framework import generics, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from api.models.empresa_model import Empresa
from api.serializers import empresa_serializer


class CreateEmpresaApiView(generics.CreateAPIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    queryset = Empresa.objects.all()
    serializer_class = empresa_serializer.CreateEmpresaSerializer

    def create(self, request, *args, **kwargs):
        data = request.data.copy()

        dominio = (data.get("dominio_correo") or data.get("dominio") or "").strip().lower().lstrip("@")
        if dominio:
            data["dominio_correo"] = dominio
            data["dominio"] = dominio

        nombre_admin = (data.get("nombre_admin") or "").strip()
        email_admin = (data.get("email_admin") or "").strip().lower()
        password_admin = (data.get("password_admin") or "").strip()
        plan_suscripcion = (data.get("plan_suscripcion") or "pro").strip()

        if not email_admin or not password_admin:
            return Response(
                {"detail": "El correo y la contraseña del administrador son obligatorios."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if len(password_admin) < 8:
            return Response(
                {"detail": "La contraseña del administrador debe tener al menos 8 caracteres."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if dominio and ("@" not in email_admin or email_admin.split("@")[-1] != dominio):
            return Response(
                {"detail": f"El correo del administrador debe pertenecer al dominio @{dominio}."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        Usuario = apps.get_model("api", "Usuario")
        CentroTrabajo = apps.get_model("api", "Centro_trabajo")

        if Usuario.objects.filter(email=email_admin).exists():
            return Response(
                {"detail": "Ya existe un usuario registrado con ese correo electrónico."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer = self.get_serializer(data=data)
        serializer.is_valid(raise_exception=True)

        supabase_uid = None

        try:
            with transaction.atomic():
                empresa = serializer.save()

                campos_empresa = {f.name for f in Empresa._meta.fields}
                actualizado = False
                if dominio and "dominio_correo" in campos_empresa and not getattr(empresa, "dominio_correo", None):
                    empresa.dominio_correo = dominio
                    actualizado = True
                elif dominio and "dominio" in campos_empresa and not getattr(empresa, "dominio", None):
                    empresa.dominio = dominio
                    actualizado = True
                if email_admin and "email" in campos_empresa and not getattr(empresa, "email", None):
                    empresa.email = email_admin
                    actualizado = True
                if actualizado:
                    empresa.save()

                centro_kwargs = {
                    "nombre": f"Matriz - {empresa.nombre}",
                    "empresa": empresa,
                }
                campos_centro = {f.name for f in CentroTrabajo._meta.fields}
                if "direccion" in campos_centro:
                    centro_kwargs["direccion"] = "Oficina Central"
                if "num_empleados" in campos_centro:
                    centro_kwargs["num_empleados"] = 1
                elif "total_empleados" in campos_centro:
                    centro_kwargs["total_empleados"] = 1

                centro = CentroTrabajo.objects.create(**centro_kwargs)

                supabase_url = os.getenv("SUPABASE_URL", "").rstrip("/")
                service_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")

                resp = requests.post(
                    f"{supabase_url}/auth/v1/admin/users",
                    headers={
                        "apikey": service_key,
                        "Authorization": f"Bearer {service_key}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "email": email_admin,
                        "password": password_admin,
                        "email_confirm": True,
                        "user_metadata": {
                            "nombre": nombre_admin or "Administrador",
                            "rol": "administrador",
                            "plan": plan_suscripcion,
                        },
                    },
                    timeout=10,
                )

                if resp.status_code >= 400:
                    err_json = resp.json()
                    msg = err_json.get("msg") or err_json.get("message") or "No se pudo crear la cuenta en Supabase."
                    raise ValueError(msg)

                supabase_uid = resp.json().get("id")

                campos_usuario = {f.name for f in Usuario._meta.fields}
                usuario_kwargs = {
                    "email": email_admin,
                    "centro_trabajo": centro,
                }
                if "empresa" in campos_usuario:
                    usuario_kwargs["empresa"] = empresa
                if "nombre" in campos_usuario:
                    usuario_kwargs["nombre"] = nombre_admin or "Administrador"
                if "rol" in campos_usuario:
                    usuario_kwargs["rol"] = "administrador"
                if "supabase_uid" in campos_usuario and supabase_uid:
                    usuario_kwargs["supabase_uid"] = supabase_uid
                if "activo" in campos_usuario:
                    usuario_kwargs["activo"] = True

                usuario = Usuario.objects.create(**usuario_kwargs)

                if supabase_uid:
                    auth_user, _ = User.objects.get_or_create(
                        username=supabase_uid,
                        defaults={"email": email_admin},
                    )
                    grupo_admin, _ = Group.objects.get_or_create(name="administrador")
                    auth_user.groups.clear()
                    auth_user.groups.add(grupo_admin)

            respuesta = serializer.data
            respuesta["usuario_admin_id"] = usuario.id
            headers = self.get_success_headers(serializer.data)
            return Response(respuesta, status=status.HTTP_201_CREATED, headers=headers)

        except Exception as exc:
            if supabase_uid:
                requests.delete(
                    f"{os.getenv('SUPABASE_URL', '').rstrip('/')}/auth/v1/admin/users/{supabase_uid}",
                    headers={
                        "apikey": os.getenv("SUPABASE_SERVICE_ROLE_KEY", ""),
                        "Authorization": f"Bearer {os.getenv('SUPABASE_SERVICE_ROLE_KEY', '')}",
                    },
                    timeout=10,
                )
            return Response(
                {"detail": f"Error al completar el registro empresarial: {exc}"},
                status=status.HTTP_400_BAD_REQUEST,
            )
##READ

##List
class ListEmpresaApiView(APIView):
    def get(self, request):
        empresa = Empresa.objects.all()
        data = empresa_serializer.ListEmpresaSerializer(empresa, many=True).data
        return Response (data)

##Detail
class DetailEmpresaApiView(APIView):
    def get(self, request, id):
        empresa = Empresa.objects.get(pk = id)
        data = empresa_serializer.DetailEmpresaSerializer(empresa).data
        return Response (data)    

##UPDATE
class UpdateEmpresaApiView(generics.UpdateAPIView):
    queryset = Empresa.objects.all()
    serializer_class = empresa_serializer.UpdateEmpresaSerializer

##DELETE
class DeleteEmpresaApiView(generics.DestroyAPIView):
    queryset = Empresa.objects.all()
    serializer_class = empresa_serializer.DeleteEmpresaSerializer