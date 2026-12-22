"""Unit tests for TrafficPatternSimulator random-driven behaviour."""

import random
from unittest.mock import MagicMock, patch

import pytest

from d_fake_seeder.domain.torrent.simulation import traffic_patterns
from d_fake_seeder.domain.torrent.simulation.traffic_patterns import TrafficPatternSimulator


@pytest.fixture
def simulator():
    """Simulator built against default (empty) simulation settings."""
    settings = MagicMock()
    settings.simulation = {}
    with patch.object(traffic_patterns.AppSettings, "get_instance", return_value=settings):
        yield TrafficPatternSimulator("balanced")


def test_module_rng_uses_os_entropy():
    assert isinstance(traffic_patterns._rng, random.SystemRandom)


def test_peer_interaction_fields_are_within_expected_ranges(simulator):
    for idx in range(50):
        event = simulator._generate_peer_interaction(1000.0, idx)
        octets = [int(part) for part in event["ip_address"].split(".")]
        assert 1 <= octets[0] <= 223
        assert all(1 <= octet <= 254 for octet in octets[1:])
        assert 6881 <= event["port"] <= 6889 or 49152 <= event["port"] <= 65535
        assert event["interaction_type"] in {"connect", "disconnect", "piece_exchange", "keep_alive"}
        assert 1024 <= event["bytes_exchanged"] <= 1024 * 1024
        if event["interaction_type"] != "connect":
            assert event["duration"] == 0


def test_simulate_peer_interactions_returns_sorted_events(simulator):
    events = simulator.simulate_peer_interactions(10)
    assert len(events) == 10
    timestamps = [event["timestamp"] for event in events]
    assert timestamps == sorted(timestamps)


def test_network_congestion_factor_stays_within_bounds(simulator):
    for step in range(50):
        factor = simulator._simulate_network_congestion(step * 37.0)
        # sine term in [0.5, 1.0], random factor in [0.9, 1.1]
        assert 0.45 <= factor <= 1.1


def test_burst_state_multiplies_speed(simulator):
    simulator.current_profile["burst_probability"] = 60  # always enter burst
    simulator.current_profile["idle_probability"] = 0
    speed = simulator._apply_burst_idle_states(1000.0, 0.0)
    assert simulator.current_burst_state is True
    assert 5 <= simulator.burst_duration <= 30
    assert 2000.0 <= speed <= 5000.0


def test_idle_state_reduces_speed(simulator):
    simulator.current_profile["burst_probability"] = 0
    simulator.current_profile["idle_probability"] = 300  # always enter idle
    speed = simulator._apply_burst_idle_states(1000.0, 0.0)
    assert simulator.idle_state is True
    assert 10 <= simulator.idle_duration <= 120
    assert 100.0 <= speed <= 300.0


def test_realistic_speed_is_clamped(simulator):
    for _ in range(20):
        speed = simulator._calculate_realistic_speed(100_000, "upload", 0.0)
        assert 1024 <= speed <= 300_000
