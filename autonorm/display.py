"""
display.py — 終端機即時音量顯示

使用 rich 函式庫在終端機顯示即時的音量電平 bar 與 AGC 狀態。
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass

from rich.console import Console
from rich.live import Live
from rich.table import Table
from rich.progress import BarColumn, Progress, TextColumn
from rich.text import Text

_console = Console()


@dataclass
class DisplayState:
    rms_db: float = -100.0
    gain_db: float = 0.0
    system_volume_db: float = 0.0
    is_noise: bool = False
    enabled: bool = True


def _make_table(state: DisplayState) -> Table:
    """建立即時顯示的 rich Table。"""
    table = Table.grid(padding=(0, 1))
    table.add_column(width=16, justify="right")
    table.add_column(width=40)
    table.add_column(width=10, justify="left")

    # RMS 電平 bar（-60 到 0 dBFS）
    rms_pct = max(0.0, min(1.0, (state.rms_db + 60.0) / 60.0))
    rms_bar = _make_bar(rms_pct, color="green" if rms_pct < 0.75 else "yellow" if rms_pct < 0.9 else "red")
    table.add_row(
        Text("音量 RMS", style="bold"),
        rms_bar,
        Text(f"{state.rms_db:+.1f} dBFS", style="cyan"),
    )

    # AGC 增益 bar（-30 到 +12 dBFS）
    gain_range = 42.0  # 12 - (-30)
    gain_pct = max(0.0, min(1.0, (state.gain_db + 30.0) / gain_range))
    gain_color = "blue" if state.gain_db >= 0 else "magenta"
    gain_bar = _make_bar(gain_pct, color=gain_color)
    table.add_row(
        Text("AGC 增益", style="bold"),
        gain_bar,
        Text(f"{state.gain_db:+.1f} dB", style="cyan"),
    )

    # 系統音量
    vol_pct = max(0.0, min(1.0, (state.system_volume_db + 65.25) / 65.25))
    vol_bar = _make_bar(vol_pct, color="white")
    table.add_row(
        Text("系統音量", style="bold"),
        vol_bar,
        Text(f"{state.system_volume_db:.1f} dB", style="cyan"),
    )

    # 狀態列
    if not state.enabled:
        status = Text("● 已暫停", style="bold yellow")
    elif state.is_noise:
        status = Text("◌ 靜音閘門", style="dim")
    else:
        status = Text("● 正規化中", style="bold green")

    table.add_row(Text("狀態", style="bold"), status, Text(""))

    return table


def _make_bar(pct: float, width: int = 38, color: str = "green") -> Text:
    """建立指定比例的文字進度條。"""
    filled = int(pct * width)
    empty = width - filled
    bar = Text()
    bar.append("█" * filled, style=color)
    bar.append("░" * empty, style="dim")
    return bar


class LiveDisplay:
    """
    在終端機持續更新顯示的即時音量監視器。

    用法：
        display = LiveDisplay()
        display.start()
        display.update(rms_db=-20.0, gain_db=3.0, system_volume_db=-10.0)
        display.stop()
    """

    def __init__(self, refresh_rate: float = 15.0) -> None:
        self._state = DisplayState()
        self._lock = threading.Lock()
        self._refresh_rate = refresh_rate
        self._live: Live | None = None

    def start(self) -> None:
        """啟動即時顯示（佔用目前終端機）。"""
        self._live = Live(
            self._render(),
            console=_console,
            refresh_per_second=self._refresh_rate,
            transient=False,
        )
        self._live.start()

    def stop(self) -> None:
        """停止即時顯示。"""
        if self._live:
            self._live.stop()
            self._live = None

    def update(
        self,
        rms_db: float,
        gain_db: float,
        system_volume_db: float,
        is_noise: bool = False,
        enabled: bool = True,
    ) -> None:
        """更新顯示狀態（thread-safe）。"""
        with self._lock:
            self._state.rms_db = rms_db
            self._state.gain_db = gain_db
            self._state.system_volume_db = system_volume_db
            self._state.is_noise = is_noise
            self._state.enabled = enabled

        if self._live:
            self._live.update(self._render())

    def _render(self) -> Table:
        with self._lock:
            state = DisplayState(
                rms_db=self._state.rms_db,
                gain_db=self._state.gain_db,
                system_volume_db=self._state.system_volume_db,
                is_noise=self._state.is_noise,
                enabled=self._state.enabled,
            )
        return _make_table(state)

    def __enter__(self) -> "LiveDisplay":
        self.start()
        return self

    def __exit__(self, *args: object) -> None:
        self.stop()
