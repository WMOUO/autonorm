"""
analyzer.py — 音訊電平分析

計算音訊 block 的 RMS（均方根）電平，以 dBFS 表示。
"""

from __future__ import annotations

import numpy as np

# 避免 log(0) 的最小 RMS 值
_MIN_RMS = 1e-10

# 靜音時回傳的 dB 值
SILENCE_DB = -100.0


def compute_rms(audio: np.ndarray) -> float:
    """
    計算音訊陣列的 RMS 值（線性，0.0–1.0）。

    Args:
        audio: shape (N,) 或 (N, channels) 的 float32 陣列

    Returns:
        RMS 線性值
    """
    return float(np.sqrt(np.mean(audio ** 2)))


def compute_rms_db(audio: np.ndarray) -> float:
    """
    計算音訊陣列的 RMS 電平（dBFS）。

    Args:
        audio: shape (N,) 或 (N, channels) 的 float32 陣列

    Returns:
        dBFS 電平，靜音時回傳 SILENCE_DB (-100.0)
    """
    rms = compute_rms(audio)
    if rms < _MIN_RMS:
        return SILENCE_DB
    return 20.0 * np.log10(rms)


def db_to_scalar(db: float) -> float:
    """將 dB 值轉換為線性比例（例如 -6dB → 0.5）。"""
    return 10.0 ** (db / 20.0)


def scalar_to_db(scalar: float) -> float:
    """將線性比例轉換為 dB 值（例如 0.5 → -6dB）。"""
    if scalar < _MIN_RMS:
        return SILENCE_DB
    return 20.0 * np.log10(scalar)
