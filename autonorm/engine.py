"""
engine.py — 正規化引擎主迴圈

整合：capture → analyze → noise_gate → AGC → volume_control
提供 start/stop/pause 控制介面，可從 CLI 或系統托盤呼叫。
"""

from __future__ import annotations

import threading
import time
from typing import Callable, Optional

import numpy as np

from autonorm.config import Config
from autonorm.analyzer import compute_rms_db
from autonorm.agc import AGC
from autonorm.noise_gate import NoiseGate


class NormEngine:
    """
    音量正規化引擎。

    Args:
        config:       設定物件
        on_update:    每次處理後的回呼，簽名 (rms_db, gain_db, system_vol_db, is_noise)
    """

    def __init__(
        self,
        config: Config,
        on_update: Optional[Callable[[float, float, float, bool], None]] = None,
    ) -> None:
        self._config = config
        self._on_update = on_update

        self._agc = AGC(
            target_db=config.target_db,
            attack_ms=config.attack_ms,
            release_ms=config.release_ms,
            max_boost_db=config.max_boost_db,
            max_cut_db=config.max_cut_db,
            samplerate=config.samplerate,
            blocksize=config.blocksize,
        )
        self._gate = NoiseGate(floor_db=config.noise_gate_db)

        self._enabled = True
        self._running = False
        self._stream = None
        self._vol_ctrl = None
        self._lock = threading.Lock()

    def _audio_callback(self, indata: np.ndarray, frames: int, time_info, status) -> None:
        """sounddevice 音訊回呼，在音訊執行緒中執行。"""
        if not self._enabled or self._vol_ctrl is None:
            return

        rms_db = compute_rms_db(indata)
        is_noise = self._gate.is_noise(rms_db)

        with self._lock:
            if is_noise:
                gain_db = self._agc.current_gain_db  # 不更新，維持現狀
            else:
                gain_db = self._agc.update(rms_db)

            self._vol_ctrl.apply_gain_db(gain_db)
            sys_vol_db = self._vol_ctrl.get_volume_db()

        if self._on_update:
            self._on_update(rms_db, gain_db, sys_vol_db, is_noise)

    def start(self) -> None:
        """啟動引擎（會阻塞直到 stop() 被呼叫）。"""
        # 延遲 import 以便在非 Windows 環境下執行測試
        import sys
        if sys.platform != "win32":
            raise RuntimeError("autonorm 引擎僅支援 Windows 系統。")

        from autonorm.capture import create_stream
        from autonorm.volume_control import WindowsVolumeController

        self._vol_ctrl = WindowsVolumeController()
        self._running = True

        try:
            self._stream = create_stream(
                callback=self._audio_callback,
                samplerate=self._config.samplerate,
                blocksize=self._config.blocksize,
            )
            with self._stream:
                while self._running:
                    time.sleep(0.05)
        finally:
            self._running = False
            if self._vol_ctrl:
                self._vol_ctrl.restore()

    def stop(self) -> None:
        """停止引擎（thread-safe）。"""
        self._running = False

    def pause(self) -> None:
        """暫停正規化（不停止串流，但不調整音量）。"""
        self._enabled = False

    def resume(self) -> None:
        """恢復正規化。"""
        self._enabled = True

    @property
    def is_enabled(self) -> bool:
        return self._enabled

    @property
    def is_running(self) -> bool:
        return self._running

    def reconfigure(self, config: Config) -> None:
        """動態更新設定（thread-safe）。"""
        with self._lock:
            self._config = config
            self._agc.reconfigure(
                target_db=config.target_db,
                attack_ms=config.attack_ms,
                release_ms=config.release_ms,
                max_boost_db=config.max_boost_db,
                max_cut_db=config.max_cut_db,
                samplerate=config.samplerate,
                blocksize=config.blocksize,
            )
            self._gate.floor_db = config.noise_gate_db
