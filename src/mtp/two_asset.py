"""Two-asset market and rectangular inventory contract for the covariance benchmark."""

import math
from dataclasses import dataclass
from fractions import Fraction

import numpy as np

from mtp.accounting import inventory_change, project_inventory
from mtp.events import MarketConfig
from mtp.inventory_control import ControlConfig, _units


def frozen_array(value):
    array = np.asarray(value, dtype=float)
    return np.frombuffer(array.tobytes(), dtype=float).reshape(array.shape)


@dataclass(frozen=True)
class TwoAssetMarket:
    assets: tuple[MarketConfig, MarketConfig]
    correlation: float = 0

    def __post_init__(self):
        object.__setattr__(self, "assets", tuple(self.assets))
        if len(self.assets) != 2:
            raise ValueError("the benchmark requires exactly two assets")
        if self.assets[0].horizon != self.assets[1].horizon:
            raise ValueError("asset horizons must agree")
        if not math.isfinite(self.correlation) or not -1 <= self.correlation <= 1:
            raise ValueError("correlation must be finite and within [-1, 1]")

    @property
    def horizon(self):
        return self.assets[0].horizon

    @property
    def covariance(self):
        first, second = (asset.volatility for asset in self.assets)
        cross = self.correlation * first * second
        return np.array([[first**2, cross], [cross, second**2]])


@dataclass(frozen=True)
class TwoAssetConfig:
    inventory_limits: tuple[float, float]
    inventory_steps: tuple[float, float] = (1, 1)
    risk_aversion: float = 0.1
    time_steps: int = 100

    def __post_init__(self):
        for name in ("inventory_limits", "inventory_steps"):
            object.__setattr__(self, name, tuple(getattr(self, name)))
            if len(getattr(self, name)) != 2:
                raise ValueError("inventory configuration requires two components")
        for limit, step in zip(self.inventory_limits, self.inventory_steps):
            ControlConfig(limit, step, self.risk_aversion, self.time_steps)


def inventory_grid(config):
    axes = []
    for limit, step in zip(config.inventory_limits, config.inventory_steps):
        half = _units(limit, step, "inventory limit")
        axes.append(np.array([float(i * Fraction(str(step))) for i in range(-half, half + 1)]))
    return tuple(axes), np.stack(np.meshgrid(*axes, indexing="ij"), axis=-1).reshape(-1, 2)


def transitions(market, config):
    """Yield every configured mark's admissible source/target indices on the flat grid."""
    axes, _ = inventory_grid(config)
    indices = np.arange(len(axes[0]) * len(axes[1])).reshape(len(axes[0]), len(axes[1]))
    for asset, specification in enumerate(market.assets):
        for bucket in specification.sizes:
            jump = _units(bucket.size, config.inventory_steps[asset], "request size")
            if jump >= indices.shape[asset]:
                continue
            low = [slice(None), slice(None)]
            high = low.copy()
            low[asset], high[asset] = slice(None, -jump), slice(jump, None)
            first, second = indices[tuple(low)].ravel(), indices[tuple(high)].ravel()
            for sign, source, target in ((1, first, second), (-1, second, first)):
                for flow in specification.flows:
                    yield asset, bucket, flow, sign, source, target


def checked_time(market, time):
    if not math.isfinite(time) or not 0 <= time <= market.horizon:
        raise ValueError("time must be within the solution horizon")


def checked_inventory(config, inventory):
    q = np.asarray(inventory, dtype=float)
    if q.shape != (2,):
        raise ValueError("inventory must have two components")
    indices = []
    for value, limit, step in zip(q, config.inventory_limits, config.inventory_steps):
        index = _units(float(value), step, "inventory")
        if abs(value) > limit:
            raise ValueError("inventory exceeds the solution limit")
        indices.append(index + _units(limit, step, "inventory limit"))
    return q, tuple(indices)


def checked_request(market, config, inventory, asset, side, size, flow):
    q, _ = checked_inventory(config, inventory)
    if type(asset) is not int or asset not in (0, 1):
        raise ValueError("asset must be 0 or 1")
    specification = market.assets[asset]
    bucket = next((b for b in specification.sizes if b.size == size), None)
    category = next((f for f in specification.flows if f.name == flow), None)
    if bucket is None or category is None:
        raise ValueError("request size or flow is absent from the control model")
    change = inventory_change(side, size)
    after = q.copy()
    after[asset] = project_inventory(float(q[asset]), change)
    checked_inventory(config, after)
    return q, after, bucket, category, 1 if side == "bid" else -1
