"""tests/test_analyzer.py — analyzer 模組單元測試"""

import numpy as np
import pytest

from autonorm.analyzer import (
    compute_rms,
    compute_rms_db,
    db_to_scalar,
    scalar_to_db,
    SILENCE_DB,
)


class TestComputeRms:
    def test_full_scale_sine(self):
        """1kHz 滿刻度正弦波的 RMS 應約為 0.707（1/√2）。"""
        t = np.linspace(0, 1, 44100, dtype=np.float32)
        sine = np.sin(2 * np.pi * 1000 * t)
        rms = compute_rms(sine)
        assert abs(rms - 1 / np.sqrt(2)) < 0.01

    def test_silence_is_zero(self):
        silence = np.zeros(2048, dtype=np.float32)
        assert compute_rms(silence) == pytest.approx(0.0)

    def test_stereo_input(self):
        """支援 (N, 2) 的立體聲陣列。"""
        stereo = np.ones((1024, 2), dtype=np.float32) * 0.5
        rms = compute_rms(stereo)
        assert rms == pytest.approx(0.5, abs=1e-6)


class TestComputeRmsDb:
    def test_full_scale_returns_minus_3db(self):
        """滿刻度正弦波 RMS ≈ -3 dBFS。"""
        t = np.linspace(0, 1, 44100, dtype=np.float32)
        sine = np.sin(2 * np.pi * 1000 * t)
        db = compute_rms_db(sine)
        assert abs(db - (-3.01)) < 0.1

    def test_silence_returns_silence_db(self):
        silence = np.zeros(2048, dtype=np.float32)
        assert compute_rms_db(silence) == SILENCE_DB

    def test_half_amplitude(self):
        """振幅 0.5 的訊號 RMS 應約為 -9 dBFS（0.5/√2 → -9.03 dB）。"""
        t = np.linspace(0, 1, 44100, dtype=np.float32)
        sine = 0.5 * np.sin(2 * np.pi * 1000 * t)
        db = compute_rms_db(sine)
        assert abs(db - (-9.03)) < 0.1


class TestDbConversions:
    def test_zero_db_is_one(self):
        assert db_to_scalar(0.0) == pytest.approx(1.0)

    def test_minus_6db_is_half(self):
        assert db_to_scalar(-6.0206) == pytest.approx(0.5, abs=0.001)

    def test_roundtrip(self):
        """db_to_scalar 與 scalar_to_db 應互為反函式。"""
        for db in [-60.0, -20.0, -6.0, 0.0]:
            assert scalar_to_db(db_to_scalar(db)) == pytest.approx(db, abs=0.01)

    def test_scalar_zero_returns_silence(self):
        assert scalar_to_db(0.0) == SILENCE_DB
