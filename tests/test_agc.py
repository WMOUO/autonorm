"""tests/test_agc.py — AGC 模組單元測試"""

import pytest
from autonorm.agc import AGC


def make_agc(**kwargs) -> AGC:
    defaults = dict(
        target_db=-20.0,
        attack_ms=100.0,
        release_ms=800.0,
        max_boost_db=12.0,
        max_cut_db=-30.0,
        samplerate=44100,
        blocksize=2048,
    )
    defaults.update(kwargs)
    return AGC(**defaults)


class TestAGCInit:
    def test_initial_gain_is_zero(self):
        agc = make_agc()
        assert agc.current_gain_db == 0.0

    def test_attack_faster_than_release(self):
        """attack 係數應大於 release 係數（attack 更快）。"""
        agc = make_agc(attack_ms=50.0, release_ms=500.0)
        assert agc.attack_coeff > agc.release_coeff


class TestAGCUpdate:
    def test_loud_signal_reduces_gain(self):
        """輸入比目標大聲時，增益應往負方向移動（降低音量）。"""
        agc = make_agc(target_db=-20.0)
        # 訊號為 -5 dBFS，比目標 -20 dBFS 大 15 dB → 需要降低增益
        gain = agc.update(-5.0)
        assert gain < 0.0

    def test_quiet_signal_increases_gain(self):
        """輸入比目標小聲時，增益應往正方向移動（提高音量）。"""
        agc = make_agc(target_db=-20.0)
        # 訊號為 -40 dBFS，比目標 -20 dBFS 小 20 dB → 需要提高增益
        gain = agc.update(-40.0)
        assert gain > 0.0

    def test_silence_does_not_update(self):
        """靜音時增益應維持不變。"""
        agc = make_agc(target_db=-20.0)
        agc.current_gain_db = 5.0  # 手動設定初始增益
        gain = agc.update(-100.0)  # SILENCE_DB
        assert gain == pytest.approx(5.0)

    def test_gain_clamped_to_max_boost(self):
        """增益補償不應超過 max_boost_db。"""
        agc = make_agc(target_db=-20.0, max_boost_db=12.0, release_ms=1.0)
        # 極小訊號，多次更新讓增益收斂
        for _ in range(1000):
            agc.update(-80.0)
        assert agc.current_gain_db <= 12.0 + 0.01

    def test_gain_clamped_to_max_cut(self):
        """增益削減不應超過 max_cut_db（絕對值）。"""
        agc = make_agc(target_db=-20.0, max_cut_db=-30.0, attack_ms=1.0)
        # 極大訊號，多次更新讓增益收斂
        for _ in range(1000):
            agc.update(0.0)  # 0 dBFS，非常大聲
        assert agc.current_gain_db >= -30.0 - 0.01

    def test_converges_toward_target(self):
        """持續輸入相同訊號，增益應收斂（不發散）。"""
        agc = make_agc(target_db=-20.0, attack_ms=50.0, release_ms=50.0)
        prev_gain = None
        for _ in range(500):
            gain = agc.update(-30.0)
            if prev_gain is not None:
                # 增益應單調遞增（往目標靠近）或已收斂
                assert gain >= prev_gain - 0.001
            prev_gain = gain


class TestAGCReset:
    def test_reset_clears_gain(self):
        agc = make_agc()
        agc.update(-5.0)
        assert agc.current_gain_db != 0.0
        agc.reset()
        assert agc.current_gain_db == 0.0


class TestAGCReconfigure:
    def test_reconfigure_target(self):
        agc = make_agc(target_db=-20.0, samplerate=44100, blocksize=2048)
        agc.reconfigure(target_db=-14.0, samplerate=44100, blocksize=2048)
        assert agc.target_db == -14.0

    def test_reconfigure_updates_coeffs(self):
        agc = make_agc(attack_ms=100.0, samplerate=44100, blocksize=2048)
        old_coeff = agc.attack_coeff
        agc.reconfigure(attack_ms=50.0, samplerate=44100, blocksize=2048)
        # 更短的 attack_ms 對應更大的係數
        assert agc.attack_coeff > old_coeff
