"""
volume_control.py — Windows 系統音量控制

使用 pycaw 操作 Windows Core Audio API，
讀取與設定系統主音量（IAudioEndpointVolume）。

注意：此模組僅在 Windows 上可用。
"""

from __future__ import annotations

import sys

if sys.platform != "win32":
    raise ImportError("volume_control 模組僅支援 Windows 系統。")

from ctypes import cast, POINTER
from comtypes import CLSCTX_ALL
from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume

# Windows IAudioEndpointVolume 的 dB 範圍（通常為 -65.25 到 0.0）
_VOL_MIN_DB = -65.25
_VOL_MAX_DB = 0.0


class WindowsVolumeController:
    """
    Windows 系統主音量控制器。

    建立時會記錄初始音量，程式結束時可透過 restore() 還原。
    """

    def __init__(self) -> None:
        devices = AudioUtilities.GetSpeakers()
        interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
        self._vol: IAudioEndpointVolume = cast(interface, POINTER(IAudioEndpointVolume))

        # 記錄啟動時的音量（scalar 0.0–1.0），用於還原
        self._baseline_scalar: float = self._vol.GetMasterVolumeLevelScalar()

        # 記錄基準 dB（使用者目前音量），AGC 的增益調整以此為基準
        self._baseline_db: float = self._vol.GetMasterVolumeLevel()

    # ------------------------------------------------------------------
    # 讀取
    # ------------------------------------------------------------------

    def get_volume_db(self) -> float:
        """取得目前系統主音量（dBFS）。"""
        return float(self._vol.GetMasterVolumeLevel())

    def get_volume_scalar(self) -> float:
        """取得目前系統主音量（0.0–1.0）。"""
        return float(self._vol.GetMasterVolumeLevelScalar())

    # ------------------------------------------------------------------
    # 設定
    # ------------------------------------------------------------------

    def set_volume_db(self, db: float) -> None:
        """
        設定系統主音量（dBFS）。

        Args:
            db: 目標音量，超出範圍會被 clamp 到 [_VOL_MIN_DB, 0.0]
        """
        db = max(_VOL_MIN_DB, min(_VOL_MAX_DB, db))
        self._vol.SetMasterVolumeLevel(db, None)

    def set_volume_scalar(self, scalar: float) -> None:
        """
        設定系統主音量（0.0–1.0 線性比例）。

        Args:
            scalar: 目標音量比例，超出範圍會被 clamp 到 [0.0, 1.0]
        """
        scalar = max(0.0, min(1.0, scalar))
        self._vol.SetMasterVolumeLevelScalar(scalar, None)

    def apply_gain_db(self, gain_db: float) -> None:
        """
        以使用者基準音量為基礎，套用增益調整。

        例如：基準音量 -10dB，gain_db = +5 → 設定為 -5dB。

        Args:
            gain_db: 增益調整量（dB），可正可負
        """
        target_db = self._baseline_db + gain_db
        self.set_volume_db(target_db)

    # ------------------------------------------------------------------
    # 還原
    # ------------------------------------------------------------------

    def restore(self) -> None:
        """還原到程式啟動前的音量。"""
        self._vol.SetMasterVolumeLevelScalar(self._baseline_scalar, None)

    def update_baseline(self) -> None:
        """更新基準音量為目前音量（使用者手動調整音量後呼叫）。"""
        self._baseline_scalar = self._vol.GetMasterVolumeLevelScalar()
        self._baseline_db = self._vol.GetMasterVolumeLevel()
