import os
import asyncio
from contextlib import asynccontextmanager, AsyncExitStack
from typing import Annotated
from fastapi.middleware.cors import CORSMiddleware

import uvicorn
from fastapi.params import Depends
from starlette import status
from starlette.requests import Request

from auth import AuthMiddleware, UserContext
from src.models import Config, BoostHeatingRequest, BoostHotWaterRequest, WiserSchedule
from src.mqtt import WiserMqtt
from src.wiser_client import WiserClient
from aiomqtt import Client
import logging
from fastapi import FastAPI, HTTPException

from src.wiser_state import CachedWiserClient

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)


async def mqtt_main(config: Config, cached_wiser_client: CachedWiserClient):
    try:
        async with AsyncExitStack() as stack:
            mqtt_client = None
            if config.mqtt_host and not config.disable_mqtt:
                mqtt_client = await stack.enter_async_context(
                    Client(config.mqtt_host, port=config.mqtt_port, username=config.mqtt_username,
                           password=config.mqtt_password))

            mqtt = None if not mqtt_client else WiserMqtt(cached_wiser_client, mqtt_client)

            while True:
                state = await cached_wiser_client.get(ignore_cache=True)
                if mqtt:
                    await mqtt.publish_data(state)
                else:
                    logging.info("MQTT not configured or disabled, skipping publishing")
                await asyncio.sleep(60)
    except Exception:
        # We want to quit the entire application if there is an unhandled error
        logging.exception("MQTT main loop failed")
        os._exit(1)


def load_config() -> Config:
    has_mqtt = os.environ.get("MQTT_HOST")
    if has_mqtt:
        assert "MQTT_PORT" in os.environ
        assert "MQTT_USERNAME" in os.environ
        assert "MQTT_PASSWORD" in os.environ

    return Config(
        mqtt_host=os.environ.get("MQTT_HOST"),
        mqtt_port=None if not has_mqtt else int(os.environ["MQTT_PORT"]),
        mqtt_username=os.environ.get("MQTT_USERNAME"),
        mqtt_password=os.environ.get("MQTT_PASSWORD"),
        wiser_ip=os.environ["WISER_IP"],
        wiser_secret=os.environ["WISER_SECRET"],
        disable_mqtt=os.environ.get("DISABLE_MQTT", "false").lower() == "true",
        id_issuer=os.environ.get("ID_ISSUER"),
        token_audiences=os.environ.get("TOKEN_AUDIENCES").split(","),
    )


def create_fastapi():
    config = load_config()
    wiser_client = WiserClient(config.wiser_ip, config.wiser_secret)
    cached_wiser_client = CachedWiserClient(wiser_client)

    async def get_cached_wiser_client():
        return cached_wiser_client

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        task = asyncio.create_task(mqtt_main(config, cached_wiser_client))

        yield
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            logging.info("Bridge task cancelled.")

    app = FastAPI(lifespan=lifespan)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.add_middleware(AuthMiddleware, jwks_url=f"{config.id_issuer}/.well-known/jwks.json",
                       audience=config.token_audiences, issuer=config.id_issuer)

    logger = logging.getLogger("fastapi.request")
    logger.setLevel(logging.INFO)

    def get_user(request: Request) -> UserContext:
        user: UserContext | None = getattr(request.state, "user", None)
        if not user:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
        return user

    @app.middleware("http")
    async def log_requests(request: Request, call_next):
        response = await call_next(request)
        user: UserContext | None = getattr(request.state, "user", None)
        logger.info(
            f"{request.method} {request.url.path}: "
            f"status={response.status_code} user={user.name if user else None}"
        )

        return response

    @app.get("/api")
    async def index(cached_wiser: Annotated[CachedWiserClient, Depends(get_cached_wiser_client)],
                    ignore_cache: bool = False, user: UserContext = Depends(get_user)):
        info = await cached_wiser.get(ignore_cache=ignore_cache)
        return {**info.model_dump(), "user": user.model_dump()}

    @app.patch("/api/heating/{room_id}/boost")
    async def boost_heating(boost_req: BoostHeatingRequest, room_id: int,
                            cached_wiser: Annotated[CachedWiserClient, Depends(get_cached_wiser_client)],
                            user=Depends(get_user)):
        await cached_wiser.boost_heating(room_id, boost_req.temperature, boost_req.duration_minutes, user)
        info = await cached_wiser.get(ignore_cache=True)
        return info.model_dump()

    @app.patch("/api/heating/{room_id}/boost/cancel")
    async def cancel_heating_boost(room_id: int,
                                   cached_wiser: Annotated[CachedWiserClient, Depends(get_cached_wiser_client)]):
        await cached_wiser.cancel_heating_boost(room_id)
        info = await cached_wiser.get(ignore_cache=True)
        return info.model_dump()

    @app.patch("/api/hot_water/{channel_id}/boost")
    async def boost_hot_water(boost_req: BoostHotWaterRequest, channel_id: int,
                              cached_wiser: Annotated[CachedWiserClient, Depends(get_cached_wiser_client)]):
        await cached_wiser.boost_hot_water(channel_id, boost_req.duration_minutes)
        info = await cached_wiser.get(ignore_cache=True)
        return info.model_dump()

    @app.patch("/api/hot_water/{channel_id}/boost/cancel")
    async def cancel_hot_water_boost(channel_id: int,
                                     cached_wiser: Annotated[CachedWiserClient, Depends(get_cached_wiser_client)]):
        await cached_wiser.cancel_hot_water(channel_id)
        info = await cached_wiser.get(ignore_cache=True)
        return info.model_dump()

    @app.patch("/api/schedule")
    async def update_schedule(schedule: WiserSchedule,
                              cached_wiser: Annotated[CachedWiserClient, Depends(get_cached_wiser_client)],
                              user: UserContext = Depends(get_user)):
        state = await cached_wiser.get(ignore_cache=True)
        current = next((s for s in state.schedules if s.id == schedule.id), None)
        if not current:
            raise HTTPException(status_code=404, detail=f"Schedule {schedule.id} not found")
        if "admin" not in user.groups:
            raise HTTPException(status_code=403, detail=f"User {user.name} not permitted to update schedule")
        await cached_wiser.update_schedule(schedule.to_wiser())
        info = await cached_wiser.get(ignore_cache=True)
        if next((s for s in info.schedules if s.id == schedule.id), None) != schedule:
            raise HTTPException(status_code=502, detail="The hub did not apply the schedule")
        return info.model_dump()

    return app


async def start_async():
    config = uvicorn.Config(create_fastapi(), host="0.0.0.0", port=8080, log_level="info")
    server = uvicorn.Server(config)
    await server.serve()


if __name__ == '__main__':
    asyncio.run(start_async())
