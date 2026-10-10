import logging
import os

from pydantic import BaseModel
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

    async def dispatch(self, request: Request, call_next):
        # NB: Actual auth is handled before we hit this service (oauth2 proxy. traefik and pocketid)
        #     This is just to do final check and get user info from claims
        auth_header = request.headers.get("Authorization")
        if not auth_header or "Bearer " not in auth_header:
            if os.environ.get("DISABLE_AUTH") == "true":
                request.state.user = UserContext(groups=["admin"], name="Local User", given_name="Local", family_name="User")
                return await call_next(request)
            else:
                return JSONResponse(status_code=401, content={"detail": "Authorization header missing"})
        token = auth_header.split(" ")[1]
        try:
            claims = jwt.decode(token, options={"verify_signature": False}, algorithmss=["none"])
            # Should never happen
            if "thermostat" not in claims["groups"]:
                logging.error("Request with invalid claims %s", claims)
                return JSONResponse(status_code=403, content={"detail": "Thermostat group not found"})
            request.state.user = UserContext(**claims)
        except:
            logging.exception("Failed to decode token")
            return JSONResponse(status_code=401, content={"detail": "Invalid token"})
        return await call_next(request)