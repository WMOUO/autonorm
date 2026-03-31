"""
capture.py — WASAPI Loopback 系統音訊擷取

使用 sounddevice 的 WASAPI loopback 模式，
擷取 Windows 正在輸出的系統音訊（不需麥克風）。
"""

from __future__ import annotations

from typing import Callable
import sounddevice as sd
import numpy as np


def find_loopback_device() -> int:
    """
    尋找 WASAPI loopback 輸入設備。

    優先尋找名稱含 'loopback' 的設備，
    若無則回傳預設輸出設備索引（sounddevice 會自動以 loopback 模式開啟）。
    """
    devices = sd.query_devices()
    for i, d in enumerate(devices):
        if d["max_input_channels"] > 0 and "loopback" in d["name"].lower():
            return i
    # 回傳預設輸出設備，搭配 WasapiSettings(loopback=True) 使用
    default_out = sd.default.device[1]
    if default_out is None:
        raise RuntimeError("找不到可用的音訊輸出設備，請確認系統音訊設定。")
    return default_out


def list_loopback_devices() -> list[dict]:
    """列出所有可用的輸出/loopback 設備，供使用者選擇。"""
    result = []
    devices = sd.query_devices()
    for i, d in enumerate(devices):
        if d["max_output_channels"] > 0 or (
            d["max_input_channels"] > 0 and "loopback" in d["name"].lower()
        ):
            result.append({"index": i, "name": d["name"], "channels": d["max_output_channels"]})
    return result


def create_stream(
    callback: Callable[[np.ndarray, int, object, object], None],
    device: int | None = None,
    samplerate: int = 44100,
    blocksize: int = 2048,
    channels: int = 2,
) -> sd.InputStream:
    """
    建立 WASAPI loopback 輸入串流。

    Args:
        callback: 音訊回呼函式，簽名為 (indata, frames, time, status)
        device:   設備索引，None 時自動尋找 loopback 設備
        samplerate: 取樣率
        blocksize:  每次回呼的樣本數
        channels:   聲道數

    Returns:
        尚未開始的 sd.InputStream，呼叫 .start() 後開始擷取
    """
    if device is None:
        device = find_loopback_device()

    try:
        wasapi_settings = sd.WasapiSettings(loopback=True)
    except AttributeError:
        # 非 Windows 平台或 sounddevice 版本不支援 WASAPI
        raise RuntimeError(
            "此系統不支援 WASAPI loopback。autonorm 需要 Windows 系統。"
        )

    stream = sd.InputStream(
        device=device,
        channels=channels,
        samplerate=samplerate,
        blocksize=blocksize,
        dtype="float32",
        callback=callback,
        extra_settings=wasapi_settings,
    )
    return stream
