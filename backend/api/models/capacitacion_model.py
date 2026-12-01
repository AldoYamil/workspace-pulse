from django.db import models


class Capacitacion(models.Model):
    ESTADOS = (
        ("programado", "Programado"),
        ("completado", "Completado"),
        ("cancelado", "Cancelado"),
    )

    id = models.AutoField(primary_key=True)
    nombre_taller = models.CharField(max_length=100)
    descripcion = models.TextField(blank=True, default="")
    instructor = models.CharField(max_length=100)
    fecha_taller = models.DateField()
    horas_duracion = models.IntegerField()
    estado = models.CharField(max_length=20, choices=ESTADOS, default="programado")
    asistentes = models.IntegerField(default=0)
    total_asignados = models.IntegerField(default=10)
    evidencia_url = models.URLField(max_length=500, blank=True, null=True)
    planeacion = models.ForeignKey("Planeacion", on_delete=models.CASCADE)
    centro_trabajo = models.ForeignKey("Centro_trabajo", on_delete=models.CASCADE)

    def __str__(self):
        return self.nombre_taller