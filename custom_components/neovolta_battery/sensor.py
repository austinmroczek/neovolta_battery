"""Sensor platform for NeoVolta Battery."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    PERCENTAGE,
    EntityCategory,
    UnitOfEnergy,
    UnitOfPower,
    UnitOfTemperature,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    CONF_INVERTER_SN,
    CONF_STATION_ID,
    DIAGNOSTIC_FIELDS,
    DOMAIN,
    FIELD_NAMES,
)
from .coordinator import NeoVoltaConfigEntry, NeoVoltaCoordinator

LOGGER = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Station-level sensors (from get_station_realtime response keys)
# ---------------------------------------------------------------------------

@dataclass(frozen=True, kw_only=True)
class StationSensorEntityDescription(SensorEntityDescription):
    """Extends SensorEntityDescription with a data key for station realtime."""
    data_key: str = ""


STATION_SENSOR_DESCRIPTIONS: tuple[StationSensorEntityDescription, ...] = (
    StationSensorEntityDescription(
        key="battery_soc",
        data_key="batterySoc",
        name="Battery State of Charge",
        native_unit_of_measurement=PERCENTAGE,
        device_class=SensorDeviceClass.BATTERY,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    StationSensorEntityDescription(
        key="battery_power",
        data_key="batteryPower",
        name="Battery Power",
        native_unit_of_measurement=UnitOfPower.WATT,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    StationSensorEntityDescription(
        key="grid_power",
        data_key="gridPower",
        name="Grid Power",
        native_unit_of_measurement=UnitOfPower.WATT,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    StationSensorEntityDescription(
        key="use_power",
        data_key="usePower",
        name="Load Power",
        native_unit_of_measurement=UnitOfPower.WATT,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    StationSensorEntityDescription(
        key="generation_power",
        data_key="generationPower",
        name="Generation Power",
        native_unit_of_measurement=UnitOfPower.WATT,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    StationSensorEntityDescription(
        key="charge_power",
        data_key="chargePower",
        name="Charge Power",
        native_unit_of_measurement=UnitOfPower.WATT,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    StationSensorEntityDescription(
        key="discharge_power",
        data_key="dischargePower",
        name="Discharge Power",
        native_unit_of_measurement=UnitOfPower.WATT,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    StationSensorEntityDescription(
        key="battery_charge_today",
        data_key="batteryChargeToday",
        name="Battery Charge Today",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
    ),
    StationSensorEntityDescription(
        key="battery_discharge_today",
        data_key="batteryDischargeToday",
        name="Battery Discharge Today",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
    ),
    StationSensorEntityDescription(
        key="generation_today",
        data_key="generationToday",
        name="Generation Today",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
    ),
    StationSensorEntityDescription(
        key="generation_total",
        data_key="generationTotal",
        name="Total Generation",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
    ),
    StationSensorEntityDescription(
        key="purchased_today",
        data_key="purchasedToday",
        name="Grid Purchase Today",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
    ),
    StationSensorEntityDescription(
        key="grid_sell_today",
        data_key="gridSellToday",
        name="Grid Sell Today",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
    ),
    StationSensorEntityDescription(
        key="use_today",
        data_key="useToday",
        name="Load Energy Today",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
    ),
)


# ---------------------------------------------------------------------------
# Helpers for dynamic inverter sensors
# ---------------------------------------------------------------------------

def _metadata_from_unit(
    unit: str | None,
) -> tuple[SensorDeviceClass | None, str | None, SensorStateClass | None]:
    """Derive device class and state class from the API-provided unit string."""
    if unit is None:
        return None, None, None

    u = unit.strip()

    if u in ("V", "mV", "kV"):
        return SensorDeviceClass.VOLTAGE, u, SensorStateClass.MEASUREMENT
    if u in ("A", "mA"):
        return SensorDeviceClass.CURRENT, u, SensorStateClass.MEASUREMENT
    if u in ("W", "kW"):
        return SensorDeviceClass.POWER, u, SensorStateClass.MEASUREMENT
    if u in ("kWh", "Wh"):
        return SensorDeviceClass.ENERGY, u, SensorStateClass.TOTAL_INCREASING
    if u in ("°C", "C", "℃"):
        return SensorDeviceClass.TEMPERATURE, UnitOfTemperature.CELSIUS, SensorStateClass.MEASUREMENT
    if u == "Hz":
        return SensorDeviceClass.FREQUENCY, u, SensorStateClass.MEASUREMENT
    if u == "%":
        return SensorDeviceClass.BATTERY, PERCENTAGE, SensorStateClass.MEASUREMENT

    # Unknown unit — expose the raw unit but no device class
    return None, u, None


# Pack suffix that the API leaves on some names, e.g. "Remain_Capacity-battey_pack_2"
_PACK_SUFFIX = re.compile(r"[-_\s]+batt\w*?[_\s]+pack[_\s]*\d+$", re.IGNORECASE)


def _display_name(field_name: str) -> str:
    """Return a readable sensor name, keeping acronyms such as "DC" and "BMS"."""
    if field_name in FIELD_NAMES:
        return FIELD_NAMES[field_name]
    words = _PACK_SUFFIX.sub("", field_name).replace("_", " ").split()
    return " ".join(word.title() if word.islower() else word for word in words)


def _entity_category(field_name: str) -> EntityCategory | None:
    """Return the diagnostic category for technical fields."""
    if field_name.lower() in DIAGNOSTIC_FIELDS:
        return EntityCategory.DIAGNOSTIC
    return None


# ---------------------------------------------------------------------------
# DeviceInfo factories
# ---------------------------------------------------------------------------

def _inverter_device_fields(inverter_sn: str) -> dict[str, Any]:
    """Return the inverter's device fields, for DeviceInfo or the device registry."""
    return {
        "identifiers": {(DOMAIN, inverter_sn)},
        "name": "Battery System",
        "manufacturer": "NeoVolta",
        "model": "NV14",
        "model_id": "NV14-US",
        "serial_number": inverter_sn or None,
    }


def _inverter_device_info(inverter_sn: str) -> DeviceInfo:
    return DeviceInfo(**_inverter_device_fields(inverter_sn))


def _pack_device_info(
    inverter_sn: str, pack_num: int, pack_sn: str, inverter_device_id: str
) -> DeviceInfo:
    return DeviceInfo(
        identifiers={(DOMAIN, f"{inverter_sn}_pack{pack_num}")},
        name=f"Battery Pack {pack_num}",
        manufacturer="NeoVolta",
        model="NV14",
        serial_number=pack_sn,
        via_device_id=inverter_device_id,
    )


# ---------------------------------------------------------------------------
# Platform setup
# ---------------------------------------------------------------------------

async def async_setup_entry(
    hass: HomeAssistant,
    entry: NeoVoltaConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up NeoVolta Battery sensors from a config entry."""
    coordinator = entry.runtime_data

    station_id = entry.data[CONF_STATION_ID]
    inverter_sn = entry.data.get(CONF_INVERTER_SN, "")

    # Battery packs link to the inverter by device ID, so it must be registered first
    inverter_device = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id,
        **_inverter_device_fields(inverter_sn),
    )

    entities: list[SensorEntity] = []

    # Station sensors — add only those whose data key exists in the response
    station_data: dict[str, Any] = coordinator.data.get("station_realtime", {})
    for description in STATION_SENSOR_DESCRIPTIONS:
        if description.data_key in station_data:
            entities.append(
                NeoVoltaStationSensor(coordinator, entry, description, station_id)
            )

    inverter_data: dict[str, Any] = coordinator.data.get("inverter_data", {})

    # System-level inverter sensors
    for field_name, entry_data in inverter_data.get("system", {}).items():
        entities.append(
            NeoVoltaInverterSensor(
                coordinator, entry, field_name, inverter_sn, entry_data.get("unit")
            )
        )

    # Per-pack sensors — one HA device per installed battery pack
    for pack_num, pack_data in inverter_data.get("packs", {}).items():
        pack_sn = pack_data["serial_number"]
        for field_name, entry_data in pack_data["fields"].items():
            entities.append(
                NeoVoltaBatteryPackSensor(
                    coordinator, entry, field_name, inverter_sn, pack_num, pack_sn,
                    entry_data.get("unit"), inverter_device.id,
                )
            )

    async_add_entities(entities)


# ---------------------------------------------------------------------------
# Entity classes
# ---------------------------------------------------------------------------

class NeoVoltaStationSensor(
    CoordinatorEntity[NeoVoltaCoordinator], SensorEntity
):
    """A sensor representing a station-level metric from the Solarman API."""

    entity_description: StationSensorEntityDescription
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: NeoVoltaCoordinator,
        entry: NeoVoltaConfigEntry,
        description: StationSensorEntityDescription,
        station_id: int,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._station_id = station_id
        self._attr_unique_id = f"{station_id}_{description.key}"
        self._attr_device_info = _inverter_device_info(entry.data.get(CONF_INVERTER_SN, ""))

    @property
    def native_value(self) -> Any:
        station_realtime = self.coordinator.data.get("station_realtime", {})
        return station_realtime.get(self.entity_description.data_key)


class NeoVoltaInverterSensor(
    CoordinatorEntity[NeoVoltaCoordinator], SensorEntity
):
    """A dynamically created sensor for a field in the inverter's current data."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: NeoVoltaCoordinator,
        entry: NeoVoltaConfigEntry,
        field_name: str,
        inverter_sn: str,
        api_unit: str | None,
    ) -> None:
        super().__init__(coordinator)
        self._field_name = field_name
        self._inverter_sn = inverter_sn

        self._attr_unique_id = f"{inverter_sn}_{field_name}"
        self._attr_name = _display_name(field_name)
        self._attr_entity_category = _entity_category(field_name)

        device_class, unit, state_class = _metadata_from_unit(api_unit)
        self._attr_device_class = device_class
        self._attr_native_unit_of_measurement = unit
        self._attr_state_class = state_class

        self._attr_device_info = _inverter_device_info(inverter_sn)

    @property
    def native_value(self) -> Any:
        system = self.coordinator.data.get("inverter_data", {}).get("system", {})
        return system.get(self._field_name, {}).get("value")


class NeoVoltaBatteryPackSensor(
    CoordinatorEntity[NeoVoltaCoordinator], SensorEntity
):
    """A dynamically created sensor for a single battery pack."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: NeoVoltaCoordinator,
        entry: NeoVoltaConfigEntry,
        field_name: str,
        inverter_sn: str,
        pack_num: int,
        pack_sn: str,
        api_unit: str | None,
        inverter_device_id: str,
    ) -> None:
        super().__init__(coordinator)
        self._field_name = field_name
        self._inverter_sn = inverter_sn
        self._pack_num = pack_num

        self._attr_unique_id = f"{inverter_sn}_pack{pack_num}_{field_name}"
        self._attr_name = _display_name(field_name)
        self._attr_entity_category = _entity_category(field_name)

        device_class, unit, state_class = _metadata_from_unit(api_unit)
        self._attr_device_class = device_class
        self._attr_native_unit_of_measurement = unit
        self._attr_state_class = state_class

        self._attr_device_info = _pack_device_info(
            inverter_sn, pack_num, pack_sn, inverter_device_id
        )

    @property
    def native_value(self) -> Any:
        packs = self.coordinator.data.get("inverter_data", {}).get("packs", {})
        return packs.get(self._pack_num, {}).get("fields", {}).get(self._field_name, {}).get("value")
