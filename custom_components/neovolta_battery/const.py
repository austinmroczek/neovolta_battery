"""Constants for the NeoVolta Battery integration."""

DOMAIN = "neovolta_battery"

# Config entry keys
CONF_APPID = "appid"
CONF_SECRET = "secret"
CONF_USERNAME = "username"
CONF_PASSHASH = "passhash"
CONF_STATION_ID = "station_id"
CONF_INVERTER_SN = "inverter_sn"
CONF_INVERTER_ID = "inverter_id"
CONF_LOGGER_SN = "logger_sn"
CONF_LOGGER_ID = "logger_id"

# API
SOLARMAN_URL = "https://globalapi.solarmanpv.com"
DEFAULT_SCAN_INTERVAL = 300  # seconds

# API error codes, from "Response Status Code Description" at doc.solarmanpv.com.
# Any code not listed here is treated as temporary and retried on the next poll.

# The access token was rejected: log in again to get a new one
TOKEN_ERROR_CODES: frozenset[int] = frozenset({
    401,
    2101017,  # Auth token not found
    2101019,  # Auth invalid token
})
# The login itself was rejected: the user must correct the credentials
CREDENTIAL_ERROR_CODES: frozenset[int] = frozenset({
    401,
    2101018,  # Auth appId not found
    2101019,  # Auth invalid token (wrong account, password, appId or appSecret)
    2101021,  # Auth invalid appId
    2101025,  # Auth failed (invalid username or password)
    2101028,  # Auth invalid user
    2101035,  # Email not registered
})

# Inverter fields that are static (do not change during operation).
# These are logged once at startup and excluded from sensor entities.
STATIC_FIELDS: frozenset[str] = frozenset({
    "Battery_Rated_Capacity",
    "Battery_Type",
    "Battery_Voltage_Type",
    "Discharge_Current_Limit",
    "General_settings",
    "Grid_Type",
    "HMI",
    "Inverter_Type",
    "Lithium_Battery_Version_Number",
    "MAIN_1",
    "MAIN_2",
    "Protocol_Version",
    "Rated_Power",
})

# Inverter fields that duplicate data available elsewhere and should be
# dropped entirely from the returned data.
IGNORED_FIELDS: frozenset[str] = frozenset({
    "BMS_SOC",
    "SoC",
})

# Display names for fields whose API name is unclear, inconsistent between packs,
# or the same as a station sensor on the same device. Unique IDs always use the
# API name, so changing a display name never creates a new entity.
FIELD_NAMES: dict[str, str] = {
    "Battery_Power": "Inverter Battery Power",
    "Soc": "SoC",
    "Temperature-_Battery": "Battery Temperature",
}

# Technical fields shown in the device page's Diagnostic section (lowercase, as
# capitalization differs between packs)
DIAGNOSTIC_FIELDS: frozenset[str] = frozenset({
    # Inverter
    "bms_charge_voltage",
    "bms_discharge_voltage",
    "charge_current_limit",
    "grid_relay_status",
    # Battery packs
    "cycle_times",
    "failure_state",
    "requested_charging_current",
    "requested_charging_voltage",
    "requested_discharging_current",
    "warning_status",
})
