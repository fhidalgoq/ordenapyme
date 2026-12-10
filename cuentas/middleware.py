"""Middleware multi-negocio (plan.md §5.4, RN-07).

Expone `request.negocio`: el negocio del usuario autenticado, o None si no lo
hay (anónimo o superusuario de arranque). Nunca lanza error.
"""


class NegocioMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated:
            request.negocio = user.negocio
        else:
            request.negocio = None
        return self.get_response(request)