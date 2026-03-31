"""
tray.py — Windows 系統托盤圖示

使用 pystray 在系統托盤提供快速控制選單，
右鍵可開關正規化、查看狀態、結束程式。
"""

from __future__ import annotations

import threading
from io import BytesIO
from typing import Optional

from PIL import Image, ImageDraw
import pystray

from autonorm.engine import NormEngine
from autonorm.config import Config


def _create_icon_image(enabled: bool = True) -> Image.Image:
    """產生系統托盤圖示（簡單的圓形指示燈）。"""
    size = 64
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # 外圈
    draw.ellipse([4, 4, 60, 60], outline=(200, 200, 200, 255), width=3)

    # 內圓：綠色（啟用）/ 黃色（暫停）
    color = (50, 205, 50, 255) if enabled else (255, 200, 0, 255)
    draw.ellipse([12, 12, 52, 52], fill=color)

    return img


class TrayApp:
    """
    系統托盤應用程式。

    Args:
        engine: NormEngine 實例
        config: Config 物件（用於顯示目前設定）
    """

    def __init__(self, engine: NormEngine, config: Config) -> None:
        self._engine = engine
        self._config = config
        self._icon: Optional[pystray.Icon] = None
        self._last_rms_db: float = -100.0
        self._last_gain_db: float = 0.0

    def _build_menu(self) -> pystray.Menu:
        enabled = self._engine.is_enabled
        toggle_label = "⏸ 暫停正規化" if enabled else "▶ 恢復正規化"

        return pystray.Menu(
            pystray.MenuItem(
                f"autonorm {'● 運行中' if self._engine.is_running else '○ 已停止'}",
                None,
                enabled=False,
            ),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(
                f"RMS: {self._last_rms_db:+.1f} dBFS  |  增益: {self._last_gain_db:+.1f} dB",
                None,
                enabled=False,
            ),
            pystray.MenuItem(
                f"目標電平: {self._config.target_db:.0f} dBFS",
                None,
                enabled=False,
            ),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(toggle_label, self._on_toggle),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("結束 autonorm", self._on_quit),
        )

    def _on_toggle(self, icon: pystray.Icon, item: pystray.MenuItem) -> None:
        if self._engine.is_enabled:
            self._engine.pause()
        else:
            self._engine.resume()
        self._refresh()

    def _on_quit(self, icon: pystray.Icon, item: pystray.MenuItem) -> None:
        self._engine.stop()
        icon.stop()

    def _refresh(self) -> None:
        """更新圖示與選單。"""
        if self._icon:
            self._icon.icon = _create_icon_image(self._engine.is_enabled)
            self._icon.menu = self._build_menu()

    def update_stats(self, rms_db: float, gain_db: float) -> None:
        """由引擎回呼更新 RMS 與增益顯示（約每秒呼叫數次）。"""
        self._last_rms_db = rms_db
        self._last_gain_db = gain_db
        # 每 30 次更新一次選單（避免過於頻繁的 GUI 更新）
        self._refresh_counter = getattr(self, "_refresh_counter", 0) + 1
        if self._refresh_counter % 30 == 0:
            self._refresh()

    def run(self) -> None:
        """啟動系統托盤（阻塞直到使用者選擇結束）。"""
        self._icon = pystray.Icon(
            name="autonorm",
            icon=_create_icon_image(True),
            title="autonorm — 動態音量正規化",
            menu=self._build_menu(),
        )
        self._icon.run()
