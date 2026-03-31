"""
noise_gate.py — 噪音閘門

當音訊電平低於設定的閾值時，視為靜音／背景噪音，
不進行增益補償（避免放大雜音）。

此為簡單的電平閘門（level gate），非頻譜降噪。
"""

from __future__ import annotations

from autonorm.analyzer import SILENCE_DB


class NoiseGate:
    """
    電平噪音閘門。

    Args:
        floor_db: 閘門閾值（dBFS），低於此值的訊號視為噪音。
                  預設 -55.0 dBFS，對應非常安靜的環境。
    """

    def __init__(self, floor_db: float = -55.0) -> None:
        self.floor_db = floor_db

    def is_noise(self, rms_db: float) -> bool:
        """
        判斷當前 RMS 電平是否為噪音。

        Args:
            rms_db: 音訊 block 的 RMS 電平（dBFS）

        Returns:
            True 表示應視為噪音，不進行增益調整
        """
        return rms_db < self.floor_db or rms_db <= SILENCE_DB

    def passes(self, rms_db: float) -> bool:
        """is_noise 的反義，語意更清楚：True 表示訊號通過閘門（是真實音訊）。"""
        return not self.is_noise(rms_db)
