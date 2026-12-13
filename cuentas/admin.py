"""Admin de cuentas (plan.md §5.2).

El admin es la vía para crear el primer negocio, los usuarios iniciales y
las categorías/proveedores del catálogo.
"""

from django import forms
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.forms import ReadOnlyPasswordHashField

from .models import Negocio, Usuario


@admin.register(Negocio)
class NegocioAdmin(admin.ModelAdmin):
    list_display = ("nombre", "rut", "token", "creado_en")
    search_fields = ("nombre", "rut", "token")
    prepopulated_fields = {"token": ("nombre",)}
    readonly_fields = ("creado_en",)


class UsuarioCreationForm(forms.ModelForm):
    password1 = forms.CharField(label="Contraseña", widget=forms.PasswordInput)
    password2 = forms.CharField(
        label="Confirmar contraseña", widget=forms.PasswordInput
    )

    class Meta:
        model = Usuario
        fields = ("email", "nombre", "negocio", "rol", "activo")

    def clean_password2(self):
        password1 = self.cleaned_data.get("password1")
        password2 = self.cleaned_data.get("password2")
        if password1 and password2 and password1 != password2:
            raise forms.ValidationError("Las contraseñas no coinciden.")
        return password2

    def save(self, commit=True):
        usuario = super().save(commit=False)
        usuario.set_password(self.cleaned_data["password1"])
        if commit:
            usuario.save()
        return usuario


class UsuarioChangeForm(forms.ModelForm):
    password = ReadOnlyPasswordHashField(label="Contraseña")

    class Meta:
        model = Usuario
        fields = (
            "email",
            "nombre",
            "negocio",
            "rol",
            "activo",
            "password",
            "is_staff",
            "is_superuser",
            "groups",
            "user_permissions",
        )


@admin.register(Usuario)
class UsuarioAdmin(BaseUserAdmin):
    form = UsuarioChangeForm
    add_form = UsuarioCreationForm
    model = Usuario

    list_display = ("email", "nombre", "negocio", "rol", "activo", "is_staff")
    list_filter = ("negocio", "rol", "activo", "is_staff")
    search_fields = ("email", "nombre")
    ordering = ("nombre",)
    filter_horizontal = ("groups", "user_permissions")
    readonly_fields = ("ultimo_acceso", "creado_en")

    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Datos", {"fields": ("nombre", "negocio", "rol", "activo")}),
        (
            "Permisos",
            {"fields": ("is_staff", "is_superuser", "groups", "user_permissions")},
        ),
        ("Fechas", {"fields": ("ultimo_acceso", "creado_en")}),
    )
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": (
                    "email",
                    "nombre",
                    "negocio",
                    "rol",
                    "activo",
                    "password1",
                    "password2",
                ),
            },
        ),
    )