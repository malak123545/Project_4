"""Authentification par clé d'API transmise dans l'en-tête X-API-Key."""

import secrets

from fastapi import HTTPException, Request, Security, status
from fastapi.security import APIKeyHeader

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def require_api_key(request: Request, api_key: str | None = Security(api_key_header)):
    """Refuse l'appel si la clé reçue ne correspond pas à API_KEY.

    Sans clé configurée côté serveur, tous les appels protégés sont refusés.
    """
    expected = request.app.state.settings.api_key
    if expected is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Authentification non configurée sur le serveur")
    if api_key is None or not secrets.compare_digest(api_key.encode(), expected.get_secret_value().encode()):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Clé d'API absente ou invalide")
