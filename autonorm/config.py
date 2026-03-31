"""
config.py — 設定檔管理

讀寫 config.yaml，提供 Config dataclass 供各模組使用。
設定檔搜尋順序：
  1. 使用者指定的路徑
  2. 當前工作目錄 ./config.yaml
  3. 使用者家目錄 ~/.autonorm/config.yaml
  4. 套件內建預設值（不讀檔，直接用 dataclass 預設值）
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Optional

import yaml

# 使用者設定檔預設路徑
_USER_CONFIG_DIR = Path.home() / ".autonorm"
_USER_CONFIG_PATH = _USER_CONFIG_DIR / "config.yaml"


@dataclass
class Config:
    target_db: float = -20.0
    attack_ms: float = 100.0
    release_ms: float = 800.0
    max_boost_db: float = 12.0
    max_cut_db: float = -30.0
    noise_gate_db: float = -55.0
    samplerate: int = 44100
    blocksize: int = 2048

    def validate(self) -> None:
        """驗證設定值的合理範圍，不合法時拋出 ValueError。"""
        if not -80.0 <= self.target_db <= 0.0:
            raise ValueError(f"target_db 應在 -80 到 0 之間，目前為 {self.target_db}")
        if self.attack_ms <= 0:
            raise ValueError(f"attack_ms 必須大於 0，目前為 {self.attack_ms}")
        if self.release_ms <= 0:
            raise ValueError(f"release_ms 必須大於 0，目前為 {self.release_ms}")
        if self.max_boost_db < 0:
            raise ValueError(f"max_boost_db 必須 >= 0，目前為 {self.max_boost_db}")
        if self.max_cut_db > 0:
            raise ValueError(f"max_cut_db 必須 <= 0，目前為 {self.max_cut_db}")
        if self.samplerate not in (22050, 44100, 48000, 96000):
            raise ValueError(f"不支援的 samplerate: {self.samplerate}")
        if self.blocksize not in (512, 1024, 2048, 4096):
            raise ValueError(f"blocksize 應為 512/1024/2048/4096，目前為 {self.blocksize}")


def _find_config_file(path: Optional[str] = None) -> Optional[Path]:
    """依優先順序尋找設定檔，找不到回傳 None。"""
    candidates: list[Path] = []
    if path:
        candidates.append(Path(path))
    candidates.extend([
        Path.cwd() / "config.yaml",
        _USER_CONFIG_PATH,
    ])
    for p in candidates:
        if p.exists():
            return p
    return None


def load(path: Optional[str] = None) -> Config:
    """
    載入設定檔，回傳 Config 物件。

    Args:
        path: 指定設定檔路徑，None 時自動尋找

    Returns:
        Config 物件，找不到設定檔時使用預設值
    """
    config_path = _find_config_file(path)

    if config_path is None:
        return Config()

    with open(config_path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}

    # 只取 Config 欄位，忽略未知鍵
    known_fields = {f.name for f in Config.__dataclass_fields__.values()}
    filtered = {k: v for k, v in data.items() if k in known_fields}

    cfg = Config(**filtered)
    cfg.validate()
    return cfg


def save(config: Config, path: Optional[str] = None) -> Path:
    """
    儲存設定到 YAML 檔。

    Args:
        config: 要儲存的 Config 物件
        path:   目標路徑，None 時儲存到 ~/.autonorm/config.yaml

    Returns:
        實際儲存的路徑
    """
    target = Path(path) if path else _USER_CONFIG_PATH
    target.parent.mkdir(parents=True, exist_ok=True)

    with open(target, "w", encoding="utf-8") as f:
        yaml.dump(asdict(config), f, default_flow_style=False, allow_unicode=True)

    return target


def set_value(key: str, value: str, path: Optional[str] = None) -> Config:
    """
    修改設定中的單一欄位並儲存。

    Args:
        key:   欄位名稱（如 'target_db'）
        value: 新值（字串，會自動轉型）
        path:  設定檔路徑

    Returns:
        更新後的 Config 物件
    """
    cfg = load(path)
    if not hasattr(cfg, key):
        raise KeyError(f"未知的設定欄位：'{key}'，可用欄位：{list(asdict(cfg).keys())}")

    # 自動轉型
    original = getattr(cfg, key)
    try:
        converted = type(original)(value)
    except (ValueError, TypeError) as e:
        raise ValueError(f"無法將 '{value}' 轉為 {type(original).__name__}: {e}")

    setattr(cfg, key, converted)
    cfg.validate()
    save(cfg, path)
    return cfg
