"""tests/test_config.py — config 模組單元測試"""

import pytest
import tempfile
import os
from pathlib import Path

from autonorm.config import Config, load, save, set_value


class TestConfigDefaults:
    def test_default_values(self):
        cfg = Config()
        assert cfg.target_db == -20.0
        assert cfg.attack_ms == 100.0
        assert cfg.release_ms == 800.0
        assert cfg.max_boost_db == 12.0
        assert cfg.max_cut_db == -30.0
        assert cfg.noise_gate_db == -55.0
        assert cfg.samplerate == 44100
        assert cfg.blocksize == 2048

    def test_validate_passes_for_defaults(self):
        Config().validate()  # 不應拋出例外


class TestConfigValidation:
    def test_invalid_target_db(self):
        with pytest.raises(ValueError, match="target_db"):
            Config(target_db=10.0).validate()

    def test_invalid_attack_ms(self):
        with pytest.raises(ValueError, match="attack_ms"):
            Config(attack_ms=0.0).validate()

    def test_invalid_release_ms(self):
        with pytest.raises(ValueError, match="release_ms"):
            Config(release_ms=-1.0).validate()

    def test_invalid_max_boost(self):
        with pytest.raises(ValueError, match="max_boost_db"):
            Config(max_boost_db=-1.0).validate()

    def test_invalid_max_cut(self):
        with pytest.raises(ValueError, match="max_cut_db"):
            Config(max_cut_db=1.0).validate()

    def test_invalid_samplerate(self):
        with pytest.raises(ValueError, match="samplerate"):
            Config(samplerate=8000).validate()

    def test_invalid_blocksize(self):
        with pytest.raises(ValueError, match="blocksize"):
            Config(blocksize=256).validate()


class TestConfigLoadSave:
    def test_load_returns_defaults_when_no_file(self, tmp_path, monkeypatch):
        """找不到設定檔時應回傳預設值。"""
        monkeypatch.chdir(tmp_path)
        monkeypatch.setenv("HOME", str(tmp_path))
        cfg = load()
        assert cfg == Config()

    def test_save_and_load_roundtrip(self, tmp_path):
        """儲存後再載入，值應完全一致。"""
        config_file = str(tmp_path / "test_config.yaml")
        original = Config(target_db=-18.0, attack_ms=200.0)
        save(original, config_file)
        loaded = load(config_file)
        assert loaded.target_db == -18.0
        assert loaded.attack_ms == 200.0

    def test_load_ignores_unknown_keys(self, tmp_path):
        """設定檔中的未知鍵不應導致錯誤。"""
        config_file = tmp_path / "config.yaml"
        config_file.write_text("target_db: -18.0\nunknown_key: foobar\n")
        cfg = load(str(config_file))
        assert cfg.target_db == -18.0


class TestConfigSetValue:
    def test_set_float_value(self, tmp_path):
        config_file = str(tmp_path / "config.yaml")
        save(Config(), config_file)
        updated = set_value("target_db", "-18", config_file)
        assert updated.target_db == -18.0

    def test_set_int_value(self, tmp_path):
        config_file = str(tmp_path / "config.yaml")
        save(Config(), config_file)
        updated = set_value("blocksize", "4096", config_file)
        assert updated.blocksize == 4096

    def test_set_unknown_key_raises(self, tmp_path):
        config_file = str(tmp_path / "config.yaml")
        save(Config(), config_file)
        with pytest.raises(KeyError):
            set_value("nonexistent_key", "123", config_file)

    def test_set_invalid_value_raises(self, tmp_path):
        config_file = str(tmp_path / "config.yaml")
        save(Config(), config_file)
        with pytest.raises(ValueError):
            set_value("target_db", "not_a_number", config_file)
