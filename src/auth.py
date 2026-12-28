import logging
import os

from jwt import PyJWKClient
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse
import jwt

class UserContext(BaseModel):
    groups: list[str]
    name: str
    given_name: str
    family_name: str


class AuthMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, jwks_url: str, issuer: str, audience: list[str]):
        super().__init__(app)
        self.jwks_client = PyJWKClient(
            jwks_url,
            cache_jwk_set=True,
            lifespan=3600,
            timeout=5,
        )
        self.issuer = issuer
        self.audience = audience


    async def dispatch(self, request: Request, call_next):
        auth_header = request.headers.get("Authorization")
        if not auth_header or "Bearer " not in auth_header:
            return JSONResponse(status_code=401, content={"detail": "Forbidden"})
        token = auth_header.split(" ")[1]
        signing_key = await run_in_threadpool(
            self.jwks_client.get_signing_key_from_jwt, token
        )

        try:
            claims = jwt.decode(
                token,
                signing_key.key,
                algorithms=["RS256"],  # hardcode; never read it from the token
                issuer=self.issuer,
                audience=self.audience,
                options={"require": ["exp", "iss", "aud"]},
            )
            request.state.user = UserContext(**claims)
        except:
            logging.exception("Failed to decode token")
            return JSONResponse(status_code=401, content={"detail": "Invalid token"})
        return await call_next(request)