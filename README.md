# MQTT Smart Command Center

## Problem

IoT backends need to send commands to devices over unreliable networks, track whether a device responded, and avoid losing command intent when broker delivery fails temporarily. A production-style command path needs clear request IDs, device-scoped MQTT topics, response correlation, retry behavior, and observable failure handling.

## Solution

MQTT Smart Command Center is a FastAPI-based backend for creating device commands, publishing them over MQTT, consuming device responses, and tracking command status in an in-memory store. It includes a minimal device simulator, timeout-based retry worker, Python logging, and broker-free unit tests for the implemented command and response behavior.

## Architecture

High-level flow:

1. Client sends `POST /commands` with `device_id` and `command_name`.
2. Backend creates a command record with status `created` and saves it in memory.
3. Backend publishes the command to `devices/{device_id}/commands`.
4. Device simulator consumes the command and publishes a success response to `devices/{device_id}/responses`.
5. Backend response subscriber consumes `devices/+/responses` and updates matching commands to `success`.
6. Timeout worker checks commands still in `created`, retries timed-out commands, increments `retry_count`, and marks exhausted commands as `failed`.

## Features

- FastAPI command creation endpoint: `POST /commands`.
- FastAPI command status endpoint: `GET /commands/{request_id}`.
- MQTT command publishing to per-device topics.
- MQTT response subscription with request ID correlation.
- In-memory command store with save, get, status update, status filtering, and retry count updates.
- Timeout retry worker for commands that remain `created`.
- Minimal MQTT device simulator.
- Defensive handling for malformed MQTT payloads.
- Python logging for subscriber, simulator, and worker events.
- Unit tests for command storage and backend response handling without a real MQTT broker.

## Tech Stack

- Python
- FastAPI
- Pydantic
- paho-mqtt
- Uvicorn
- unittest

## How to Run

1. Create and activate a virtual environment:

```bash
python -m venv venv
source venv/bin/activate
```

2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Start an MQTT broker on `localhost:1883`.

The app reads broker settings from:

```bash
MQTT_BROKER_HOST
MQTT_BROKER_PORT
```

4. Start the API:

```bash
uvicorn src.api.main:app --reload
```

5. Start a simulator for one device:

```bash
python -m src.simulator.device device-1
```

6. Create a command:

```bash
curl -X POST http://127.0.0.1:8000/commands \
  -H "Content-Type: application/json" \
  -d '{"device_id":"device-1","command_name":"turn_on"}'
```

7. Read command status:

```bash
curl http://127.0.0.1:8000/commands/<request_id>
```

With Docker Compose, the backend is exposed on host port `8000`.

## How to Test

Run the unit tests:

```bash
python -m unittest discover -s tests
```

Current tests cover:

- command store save/get/status update/retry count behavior
- malformed backend response payload handling
- matching success response updates

The tests do not require a real MQTT broker.

## Limitations

- Command state is stored in memory and is lost on process restart.
- PostgreSQL persistence is not implemented.
- Authentication is not implemented.
- Broker startup connection failures are logged, but the backend response subscriber does not reconnect automatically after a failed startup connection.
- Retry count tracks timeout retry attempts; it is not proof that a republish reached a device.

## Future Improvements

- Add durable PostgreSQL-backed command persistence.
- Add authentication around command APIs.
- Add automatic response subscriber reconnect after broker startup failures.
- Add focused tests for timeout retry worker behavior.
