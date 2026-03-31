"""
agc.py — 自動增益控制（Automatic Gain Control）

核心演算法：
1. 根據當前 RMS 電平計算與目標電平的差值
2. 以指數移動平均（EMA）平滑增益變化：
   - 音量變大時用 attack（快速反應，避免爆音）
   - 音量變小時用 release（緩慢恢復，避免靜音段被過度放大）
3. 輸出增益值供 WindowsVolumeController 套用
"""

from __future__ import annotations

import math
import numpy as np

from autonorm.analyzer import SILENCE_DB


class AGC:
    """
    自動增益控制器。

    Args:
        target_db:    目標 RMS 電平（dBFS），預設 -20.0
        attack_ms:    大聲時降低增益的速度（毫秒）
        release_ms:   小聲時恢復增益的速度（毫秒）
        max_boost_db: 最大可增加的增益（dB），防止靜音段放大過頭
        max_cut_db:   最大可削減的增益（dB，負值）
        samplerate:   取樣率（Hz）
        blocksize:    每次處理的樣本數
    """

    def __init__(
        self,
        target_db: float = -20.0,
        attack_ms: float = 100.0,
        release_ms: float = 800.0,
        max_boost_db: float = 12.0,
        max_cut_db: float = -30.0,
        samplerate: int = 44100,
        blocksize: int = 2048,
    ) -> None:
        self.target_db = target_db
        self.max_boost_db = max_boost_db
        self.max_cut_db = max_cut_db

        # 每個 block 的時間長度（毫秒）
        block_ms = (blocksize / samplerate) * 1000.0

        # 指數移動平均係數：time_constant 越大，係數越小（越平滑）
        self.attack_coeff  = self._ema_coeff(block_ms, attack_ms)
        self.release_coeff = self._ema_coeff(block_ms, release_ms)

        # 目前的平滑增益值（dB），初始為 0（不做任何調整）
        self.current_gain_db: float = 0.0

    @staticmethod
    def _ema_coeff(block_ms: float, time_ms: float) -> float:
        """計算指數移動平均係數。time_ms 為時間常數（毫秒）。"""
        return 1.0 - math.exp(-block_ms / max(time_ms, 0.1))

    def update(self, rms_db: float) -> float:
        """
        根據當前 RMS 電平更新 AGC，回傳建議的增益調整量（dB）。

        Args:
            rms_db: 當前音訊 block 的 RMS 電平（dBFS）

        Returns:
            建議增益調整量（dB），正值表示需要放大，負值表示需要縮小
        """
        if rms_db <= SILENCE_DB:
            # 靜音：不更新增益，維持現狀
            return self.current_gain_db

        # 需要多少增益才能達到目標
        needed_gain = self.target_db - rms_db

        # 限制在允許範圍內
        needed_gain = float(np.clip(needed_gain, self.max_cut_db, self.max_boost_db))

        # 選擇係數：需要降低增益（大聲了）→ attack（快），需要提高增益（小聲了）→ release（慢）
        if needed_gain < self.current_gain_db:
            coeff = self.attack_coeff
        else:
            coeff = self.release_coeff

        # EMA 平滑
        self.current_gain_db += coeff * (needed_gain - self.current_gain_db)
        return self.current_gain_db

    def reset(self) -> None:
        """重設增益到 0，重新開始。"""
        self.current_gain_db = 0.0

    def reconfigure(
        self,
        target_db: float | None = None,
        attack_ms: float | None = None,
        release_ms: float | None = None,
        max_boost_db: float | None = None,
        max_cut_db: float | None = None,
        samplerate: int | None = None,
        blocksize: int | None = None,
    ) -> None:
        """動態更新 AGC 參數（不中斷處理）。"""
        if target_db is not None:
            self.target_db = target_db
        if max_boost_db is not None:
            self.max_boost_db = max_boost_db
        if max_cut_db is not None:
            self.max_cut_db = max_cut_db

        # 若提供了 samplerate/blocksize，重算係數
        if samplerate is not None and blocksize is not None:
            block_ms = (blocksize / samplerate) * 1000.0
            if attack_ms is not None:
                self.attack_coeff = self._ema_coeff(block_ms, attack_ms)
            if release_ms is not None:
                self.release_coeff = self._ema_coeff(block_ms, release_ms)
