"""Test settings and score weights, loaded from TOML with strict key checking."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field, fields, is_dataclass
from datetime import date, time
from pathlib import Path
from typing import Any


@dataclass
class GeneralCfg:
    top_n: int = 25


@dataclass
class RoundCfg:
    multiples: list[int] = field(default_factory=lambda: [1000, 500])
    endings: list[str] = field(default_factory=lambda: ["000", "999"])
    min_amount: float = 1000.0


@dataclass
class CalendarCfg:
    holidays: list[str] = field(default_factory=list)
    business_start: str = "07:00"
    business_end: str = "19:00"
    exclude_sources: list[str] = field(default_factory=lambda: ["system"])

    def holiday_dates(self) -> set[date]:
        return {date.fromisoformat(h) for h in self.holidays}

    def start(self) -> time:
        return time.fromisoformat(self.business_start)

    def end(self) -> time:
        return time.fromisoformat(self.business_end)


@dataclass
class ThresholdCfg:
    approval: list[float] = field(default_factory=lambda: [10000.0, 50000.0])
    below_pct: float = 0.05


@dataclass
class DuplicateCfg:
    near_days: int = 3


@dataclass
class UnusualCfg:
    rare_pair_max: int = 2
    min_user_entries: int = 30
    seldom_max_entries: int = 3


@dataclass
class SensitiveCfg:
    manual_sources: list[str] = field(default_factory=lambda: ["manual"])
    account_types: list[str] = field(default_factory=lambda: ["revenue", "cash"])
    revenue_prefixes: list[str] = field(default_factory=lambda: ["4"])
    cash_prefixes: list[str] = field(default_factory=lambda: ["10"])


@dataclass
class PeriodCfg:
    close_lag_days: int = 5
    close_dates: dict[str, str] = field(default_factory=dict)
    backdate_days: int = 30


@dataclass
class BenfordCfg:
    min_amount: float = 10.0
    spike_z: float = 3.0


DEFAULT_WEIGHTS: dict[str, float] = {
    "round_amount": 1,
    "weekend": 2,
    "holiday": 2,
    "after_hours": 2,
    "below_threshold": 3,
    "split_entries": 4,
    "unbalanced": 5,
    "duplicate_exact": 4,
    "duplicate_near": 2,
    "rare_user_account": 3,
    "manual_revenue_cash": 3,
    "after_close": 3,
    "backdated": 3,
    "seldom_used_account": 2,
    "benford_spike": 1,
}


@dataclass
class Config:
    general: GeneralCfg = field(default_factory=GeneralCfg)
    round: RoundCfg = field(default_factory=RoundCfg)
    calendar: CalendarCfg = field(default_factory=CalendarCfg)
    thresholds: ThresholdCfg = field(default_factory=ThresholdCfg)
    duplicates: DuplicateCfg = field(default_factory=DuplicateCfg)
    unusual: UnusualCfg = field(default_factory=UnusualCfg)
    sensitive: SensitiveCfg = field(default_factory=SensitiveCfg)
    period: PeriodCfg = field(default_factory=PeriodCfg)
    benford: BenfordCfg = field(default_factory=BenfordCfg)
    weights: dict[str, float] = field(default_factory=lambda: dict(DEFAULT_WEIGHTS))


class ConfigError(ValueError):
    pass


def _apply(obj: Any, data: dict[str, Any], where: str) -> None:
    known = {f.name: f for f in fields(obj)}
    for key, value in data.items():
        if key not in known:
            raise ConfigError(f"unknown key {where}{key}; known: {', '.join(sorted(known))}")
        current = getattr(obj, key)
        if is_dataclass(current):
            if not isinstance(value, dict):
                raise ConfigError(f"{where}{key} must be a table")
            _apply(current, value, f"{where}{key}.")
        elif key == "weights":
            unknown = set(value) - set(DEFAULT_WEIGHTS)
            if unknown:
                raise ConfigError(f"unknown weight(s): {', '.join(sorted(unknown))}")
            current.update({k: float(v) for k, v in value.items()})
        else:
            if isinstance(current, (int, float)) and not isinstance(value, (int, float)):
                raise ConfigError(f"{where}{key} must be a number")
            if isinstance(current, list) and not isinstance(value, list):
                raise ConfigError(f"{where}{key} must be a list")
            setattr(obj, key, value)


def load_config(path: Path | None) -> Config:
    cfg = Config()
    if path is not None:
        with open(path, "rb") as fh:
            _apply(cfg, tomllib.load(fh), "")
    return cfg


def config_from_toml(text: str) -> Config:
    cfg = Config()
    _apply(cfg, tomllib.loads(text), "")
    return cfg
