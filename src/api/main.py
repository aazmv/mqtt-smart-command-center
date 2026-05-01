from uuid import uuid4

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from src.mqtt.publisher import MqttCommandPublisher, MqttPublishError
from src.mqtt.subscriber import MqttResponseSubscriber
from src.storage.command import CommandRecord
from src.storage.database import CommandStore
from src.workers.timeout_worker import TimeoutRetryWorker


INITIAL_COMMAND_STATUS = "created"

app = FastAPI(title="MQTT Smart Command Center")
command_store = CommandStore()
command_publisher = MqttCommandPublisher()
response_subscriber = MqttResponseSubscriber(command_store)
timeout_retry_worker = TimeoutRetryWorker(command_store, command_publisher)


class CreateCommandRequest(BaseModel):
    device_id: str
    command_name: str


class CreateCommandResponse(BaseModel):
    command_id: str
    request_id: str
    status: str


class CommandStatusResponse(BaseModel):
    request_id: str
    status: str
    retry_count: int


@app.on_event("startup")
def start_response_subscriber() -> None:
    response_subscriber.start()
    timeout_retry_worker.start()


@app.on_event("shutdown")
def stop_response_subscriber() -> None:
    timeout_retry_worker.stop()
    response_subscriber.stop()


@app.post("/commands", response_model=CreateCommandResponse, status_code=201)
def create_command(payload: CreateCommandRequest) -> CreateCommandResponse:
    request_id = str(uuid4())
    command = CommandRecord(
        request_id=request_id,
        device_id=payload.device_id,
        command_name=payload.command_name,
        status=INITIAL_COMMAND_STATUS,
    )
    command_store.save(command)
    try:
        command_publisher.publish_command(command)
    except MqttPublishError as exc:
        raise HTTPException(
            status_code=503,
            detail="Command saved, but MQTT publish failed.",
        ) from exc

    return CreateCommandResponse(
        command_id=command.request_id,
        request_id=command.request_id,
        status=command.status,
    )


@app.get("/commands/{request_id}", response_model=CommandStatusResponse)
def get_command_status(request_id: str) -> CommandStatusResponse:
    command = command_store.get(request_id)
    if command is None:
        raise HTTPException(status_code=404, detail="Command not found.")

    return CommandStatusResponse(
        request_id=command.request_id,
        status=command.status,
        retry_count=command.retry_count,
    )
