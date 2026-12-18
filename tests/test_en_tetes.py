"""Non-régression du DAST : en-têtes de sécurité sur toutes les réponses."""
import pytest

EN_TETES = {
    "X-Content-Type-Options": "nosniff",
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
    "Cache-Control": "no-store",
    "Permissions-Policy": "geolocation=(), camera=(), microphone=()",
    "Cross-Origin-Resource-Policy": "same-origin",
}

ROUTES = ["/health", "/tasks", "/tasks/1", "/tasks/search?q=a", "/inexistante"]


@pytest.mark.parametrize("route", ROUTES)
def test_en_tetes_securite(client, route):
    resp = client.get(route)
    for nom, valeur in EN_TETES.items():
        assert resp.headers.get(nom) == valeur, f"{nom} absent ou incorrect sur {route}"
