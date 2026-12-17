"""Sensors for My Orange România."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import EntityCategory, UnitOfInformation
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import MyOrangeConfigEntry, MyOrangeCoordinator
from .client import to_datetime
from .const import DOMAIN, UNLIMITED


def _num(value: Any) -> float | None:
    try:
        return float(str(value).replace(",", "."))
    except (TypeError, ValueError):
        return None


def _date(value: Any):
    dt = to_datetime(value)
    return dt.date() if dt else None


@dataclass(frozen=True, kw_only=True)
class OrangeSensorDescription(SensorEntityDescription):
    value_fn: Callable[[dict[str, Any]], Any]
    attrs_fn: Callable[[dict[str, Any]], dict[str, Any]] | None = None


def _transactions(p: dict[str, Any]) -> dict[str, Any]:
    rows = []
    for t in p.get("transactions", [])[:24]:
        when = to_datetime(t.get("transDate"))
        rows.append(
            {
                "date": when.date().isoformat() if when else None,
                "amount": _num(t.get("value")),
                "balance": _num(t.get("balance")),
                "reference": t.get("ref1"),
                "msisdn": t.get("ref2"),
                "code": t.get("code"),
            }
        )
    return {"transactions": rows}


PROFILE_SENSORS: tuple[OrangeSensorDescription, ...] = (
    OrangeSensorDescription(
        key="balance",
        translation_key="balance",
        device_class=SensorDeviceClass.MONETARY,
        native_unit_of_measurement="RON",
        suggested_display_precision=2,
        value_fn=lambda p: _num(p["billing"].get("balance")),
        attrs_fn=lambda p: {
            "services": _num(p["billing"].get("balance_services")),
            "installments": _num(p["billing"].get("balance_installments")),
        },
    ),
    OrangeSensorDescription(
        key="last_bill_amount",
        translation_key="last_bill_amount",
        device_class=SensorDeviceClass.MONETARY,
        native_unit_of_measurement="RON",
        suggested_display_precision=2,
        value_fn=lambda p: _num(p["billing"].get("last_bill_amount")),
        attrs_fn=lambda p: {"reference": p["billing"].get("reference")},
    ),
    OrangeSensorDescription(
        key="last_bill_date",
        translation_key="last_bill_date",
        device_class=SensorDeviceClass.DATE,
        value_fn=lambda p: (d := p["billing"].get("last_bill_date")) and d.date(),
    ),
    OrangeSensorDescription(
        key="due_date",
        translation_key="due_date",
        device_class=SensorDeviceClass.DATE,
        value_fn=lambda p: (d := p["billing"].get("due_date")) and d.date(),
    ),
    OrangeSensorDescription(
        key="next_bill_date",
        translation_key="next_bill_date",
        device_class=SensorDeviceClass.DATE,
        value_fn=lambda p: (d := p["billing"].get("next_bill_date")) and d.date(),
    ),
    OrangeSensorDescription(
        key="thank_you_points",
        translation_key="thank_you_points",
        native_unit_of_measurement="puncte",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda p: _num(p["customer"].get("otyPoints")),
    ),
    OrangeSensorDescription(
        key="thank_you_value",
        translation_key="thank_you_value",
        device_class=SensorDeviceClass.MONETARY,
        native_unit_of_measurement="EUR",
        suggested_display_precision=2,
        value_fn=lambda p: _num(p["customer"].get("otyPointValue")),
    ),
    OrangeSensorDescription(
        key="installments",
        translation_key="installments",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda p: len(p.get("installments") or []),
        attrs_fn=lambda p: {"installments": p.get("installments") or []},
    ),
    OrangeSensorDescription(
        key="transactions",
        translation_key="transactions",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda p: len(p.get("transactions") or []),
        attrs_fn=_transactions,
    ),
)


def _subscription(line: dict[str, Any]) -> dict[str, Any]:
    return line["detail"].get("subscription") or {}


def _valid_until(line: dict[str, Any]):
    dates = [
        d for r in line["cronos"].get("resources") or [] if (d := to_datetime(r.get("validUntil")))
    ]
    return min(dates) if dates else None


LINE_SENSORS: tuple[OrangeSensorDescription, ...] = (
    OrangeSensorDescription(
        key="subscription",
        translation_key="subscription",
        value_fn=lambda l: _subscription(l).get("subscriptionName")
        or l["summary"].get("subscriptionName"),
        attrs_fn=lambda l: {
            "code": _subscription(l).get("subscriptionCode"),
            "type": l["summary"].get("subscriberTypeDisplayName"),
        },
    ),
    OrangeSensorDescription(
        key="monthly_fee",
        translation_key="monthly_fee",
        device_class=SensorDeviceClass.MONETARY,
        native_unit_of_measurement="EUR",
        suggested_display_precision=2,
        # Orange returns the fee in euro cents.
        value_fn=lambda l: (v / 100) if (v := _num(_subscription(l).get("optionAmountEurWithVat"))) is not None else None,
    ),
    OrangeSensorDescription(
        key="line_status",
        translation_key="line_status",
        value_fn=lambda l: l["detail"].get("msisdnStatus") or l["summary"].get("status"),
    ),
    OrangeSensorDescription(
        key="resources_valid_until",
        translation_key="resources_valid_until",
        device_class=SensorDeviceClass.TIMESTAMP,
        value_fn=_valid_until,
        attrs_fn=lambda l: {
            "unlimited": [
                r.get("name")
                for r in l["cronos"].get("resources") or []
                if str(r.get("total")) == UNLIMITED
            ]
        },
    ),
    OrangeSensorDescription(
        key="upgrade_eligible",
        translation_key="upgrade_eligible",
        device_class=SensorDeviceClass.DATE,
        value_fn=lambda l: _date(l["detail"].get("fidelityExpirationDate")),
    ),
    OrangeSensorDescription(
        key="phone_credit",
        translation_key="phone_credit",
        value_fn=lambda l: l["extra"].get("orangePhoneCredit"),
    ),
)


def _resource_unit(raw: str | None) -> str | None:
    low = (raw or "").lower()
    if low in ("gb", "mb", "kb"):
        return {"gb": UnitOfInformation.GIGABYTES, "mb": UnitOfInformation.MEGABYTES,
                "kb": UnitOfInformation.KILOBYTES}[low]
    if low.startswith("min"):
        return "min"
    if low.startswith("sms"):
        return "SMS"
    return raw or None


async def async_setup_entry(
    hass: HomeAssistant,
    entry: MyOrangeConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    entities: list[SensorEntity] = []
    for pid, profile in (coordinator.data or {}).get("profiles", {}).items():
        entities += [ProfileSensor(coordinator, pid, d) for d in PROFILE_SENSORS]
        for msisdn, line in profile["lines"].items():
            entities += [LineSensor(coordinator, pid, msisdn, d) for d in LINE_SENSORS]
            for res in line["cronos"].get("resources") or []:
                if res.get("name") and str(res.get("total")) != UNLIMITED:
                    entities.append(ResourceSensor(coordinator, pid, msisdn, res))
    async_add_entities(entities)


class _Base(CoordinatorEntity[MyOrangeCoordinator], SensorEntity):
    _attr_has_entity_name = True

    def _profile(self) -> dict[str, Any]:
        return (self.coordinator.data or {}).get("profiles", {}).get(self._pid, {})


class ProfileSensor(_Base):
    entity_description: OrangeSensorDescription

    def __init__(self, coordinator, pid: str, desc: OrangeSensorDescription) -> None:
        super().__init__(coordinator)
        self._pid = pid
        self.entity_description = desc
        self._attr_unique_id = f"{pid}_{desc.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"profile_{pid}")},
            name=f"Orange cont {pid}",
            manufacturer="Orange România",
            model="Cont My Orange",
            entry_type=DeviceEntryType.SERVICE,
        )

    @property
    def available(self) -> bool:
        return super().available and bool(self._profile())

    @property
    def native_value(self) -> Any:
        return self.entity_description.value_fn(self._profile())

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        fn = self.entity_description.attrs_fn
        return fn(self._profile()) if fn and self._profile() else None


class LineSensor(_Base):
    entity_description: OrangeSensorDescription

    def __init__(self, coordinator, pid: str, msisdn: str, desc: OrangeSensorDescription) -> None:
        super().__init__(coordinator)
        self._pid = pid
        self._msisdn = msisdn
        self.entity_description = desc
        self._attr_unique_id = f"{pid}_{msisdn}_{desc.key}"
        self._attr_device_info = _line_device(pid, msisdn)

    def _line(self) -> dict[str, Any]:
        return self._profile().get("lines", {}).get(self._msisdn, {})

    @property
    def available(self) -> bool:
        return super().available and bool(self._line())

    @property
    def native_value(self) -> Any:
        return self.entity_description.value_fn(self._line())

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        fn = self.entity_description.attrs_fn
        return fn(self._line()) if fn and self._line() else None


class ResourceSensor(_Base):
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:gauge"

    def __init__(self, coordinator, pid: str, msisdn: str, res: dict[str, Any]) -> None:
        super().__init__(coordinator)
        self._pid = pid
        self._msisdn = msisdn
        self._name = res["name"]
        slug = re.sub(r"[^a-z0-9]+", "_", self._name.lower()).strip("_")
        self._attr_unique_id = f"{pid}_{msisdn}_res_{slug}"
        self._attr_name = f"{self._name} rămas"
        self._attr_native_unit_of_measurement = _resource_unit(res.get("resourceUnit"))
        if self._attr_native_unit_of_measurement in (
            UnitOfInformation.GIGABYTES, UnitOfInformation.MEGABYTES, UnitOfInformation.KILOBYTES
        ):
            self._attr_device_class = SensorDeviceClass.DATA_SIZE
        self._attr_device_info = _line_device(pid, msisdn)

    def _res(self) -> dict[str, Any]:
        line = self._profile().get("lines", {}).get(self._msisdn, {})
        for r in line.get("cronos", {}).get("resources") or []:
            if r.get("name") == self._name:
                return r
        return {}

    @property
    def available(self) -> bool:
        return super().available and bool(self._res())

    @property
    def native_value(self) -> float | None:
        return _num(self._res().get("remaining"))

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        r = self._res()
        return {
            "consumed": _num(r.get("consumed")),
            "total": _num(r.get("total")),
            "valid_until": r.get("validUntil"),
        }


def _line_device(pid: str, msisdn: str) -> DeviceInfo:
    return DeviceInfo(
        identifiers={(DOMAIN, f"line_{msisdn}")},
        name=f"Orange {msisdn}",
        manufacturer="Orange România",
        model="Linie mobilă",
        via_device=(DOMAIN, f"profile_{pid}"),
        entry_type=DeviceEntryType.SERVICE,
    )
