"""Versioned messages for the initial two-node experiment."""

import json

VERSION = 1
MAX_FRAME = 250


def encode(message):
    data = json.dumps(message).encode()
    if len(data) > MAX_FRAME:
        raise ValueError("ESP-NOW message exceeds 250 bytes")
    return data


def decode(data):
    try:
        message = json.loads(data)
        if isinstance(message, dict) and message.get("v") == VERSION:
            return message
    except (ValueError, TypeError):
        pass
    return None
