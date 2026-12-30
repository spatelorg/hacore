"""Test the custom Matter devices."""

from homeassistant.components.matter.custom import get_discovery_schemas
from homeassistant.components.matter.custom.homesensor import HomeSensorRadar
from homeassistant.components.matter.custom.matterbridge import MatterBridge
from homeassistant.components.matter.discovery import DISCOVERY_SCHEMAS
from homeassistant.const import Platform

from .common import create_node_from_fixture


def test_custom_schemas_registered() -> None:
    """Test every custom schema is part of the discovery schemas of its platform."""
    custom_schemas = get_discovery_schemas()
    assert {
        Platform.BINARY_SENSOR,
        Platform.BUTTON,
        Platform.NUMBER,
        Platform.SELECT,
        Platform.SENSOR,
        Platform.SWITCH,
    } <= set(custom_schemas)
    for platform, schemas in custom_schemas.items():
        for schema in schemas:
            assert schema.platform == platform
            assert schema in DISCOVERY_SCHEMAS[platform]


def test_homesensor_attribute_decoded() -> None:
    """Test the client decodes a HomeSensor radar attribute."""
    node = create_node_from_fixture(
        "mock_occupancy_sensor", {f"1/1030/{0xFFF10001}": 40}
    )
    assert (
        node.endpoints[1].get_attribute_value(
            None, HomeSensorRadar.Attributes.RadarMaxDistance
        )
        == 40
    )


def test_matterbridge_attribute_decoded() -> None:
    """Test the client decodes an ES20M bridge attribute."""
    node = create_node_from_fixture("atios_knx_bridge", {f"29/57/{0xFFF11016}": -250})
    assert (
        node.endpoints[29].get_attribute_value(
            None, MatterBridge.Attributes.PirPercentHundredths
        )
        == -250
    )
