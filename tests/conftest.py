"""Synthetic, nonidentifying protocol examples and shared test helpers."""

from copy import deepcopy

import pytest

SUMMARY = {
    "model": "HK_PICO_1",
    "version": "1.6.146",
    "mac": "02:00:00:00:01:23",
    "host": {
        "type": "outlet_20a",
        "components": [
            {"id": "0", "functions": ["power", "toggle"]},
            {"id": "1", "functions": ["power"]},
        ],
    },
    "insert": {"type": "control", "components": []},
}
STATE = {
    "host": {
        "components": {
            "0": {"toggle": {"state": "on"}, "power": {"current": 0}},
            "1": {"power": {"current": 12.75}},
        }
    },
    "connection": {"rssi": -57},
    "insert": {"components": {}},
}


@pytest.fixture
def summary():
    return deepcopy(SUMMARY)


@pytest.fixture
def state():
    return deepcopy(STATE)
