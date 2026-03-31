"""
cli.py — 命令列介面

使用 typer 提供以下指令：
  autonorm start              # 開始正規化（顯示即時音量 bar）
  autonorm start --no-display # 靜默模式
  autonorm tray               # 啟動系統托盤模式
  autonorm status             # 顯示目前設定
  autonorm config show        # 顯示設定檔內容
  autonorm config set <key> <value>  # 修改設定
  autonorm devices            # 列出可用音訊設備
"""

from __future__ import annotations

import signal
import sys
import threading
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table
from rich import print as rprint

import autonorm.config as cfg_module
from autonorm.config import Config
from autonorm.engine import NormEngine
from autonorm.display import LiveDisplay

app = typer.Typer(
    name="autonorm",
    help="Windows 動態音量正規化工具 — 自動平衡播放音訊的大小聲",
    no_args_is_help=True,
)
config_app = typer.Typer(help="管理設定檔")
app.add_typer(config_app, name="config")

console = Console()

# 全域引擎（供 signal handler 使用）
_engine: Optional[NormEngine] = None


def _get_config(config_path: Optional[str]) -> Config:
    try:
        return cfg_module.load(config_path)
    except Exception as e:
        console.print(f"[red]設定檔載入失敗：{e}[/red]")
        raise typer.Exit(1)


@app.command()
def start(
    config_path: Optional[str] = typer.Option(None, "--config", "-c", help="設定檔路徑"),
    no_display: bool = typer.Option(False, "--no-display", help="靜默模式，不顯示即時音量"),
):
    """開始動態音量正規化（按 Ctrl+C 停止）。"""
    global _engine

    if sys.platform != "win32":
        console.print("[red]錯誤：autonorm 僅支援 Windows 系統。[/red]")
        raise typer.Exit(1)

    config = _get_config(config_path)
    display = LiveDisplay() if not no_display else None

    def on_update(rms_db: float, gain_db: float, sys_vol_db: float, is_noise: bool) -> None:
        if display:
            display.update(
                rms_db=rms_db,
                gain_db=gain_db,
                system_volume_db=sys_vol_db,
                is_noise=is_noise,
                enabled=_engine.is_enabled if _engine else True,
            )

    _engine = NormEngine(config=config, on_update=on_update)

    def _handle_sigint(sig, frame):
        console.print("\n[yellow]正在停止 autonorm...[/yellow]")
        _engine.stop()

    signal.signal(signal.SIGINT, _handle_sigint)

    console.print(
        f"[green]autonorm 啟動[/green]  目標電平 [cyan]{config.target_db:.0f} dBFS[/cyan]，"
        f"attack [cyan]{config.attack_ms:.0f}ms[/cyan]，"
        f"release [cyan]{config.release_ms:.0f}ms[/cyan]"
    )
    console.print("[dim]按 Ctrl+C 停止[/dim]\n")

    if display:
        display.start()

    try:
        _engine.start()
    finally:
        if display:
            display.stop()
        console.print("[green]autonorm 已停止，系統音量已還原。[/green]")


@app.command()
def tray(
    config_path: Optional[str] = typer.Option(None, "--config", "-c", help="設定檔路徑"),
):
    """以系統托盤模式執行（右鍵圖示可控制）。"""
    global _engine

    if sys.platform != "win32":
        console.print("[red]錯誤：autonorm 僅支援 Windows 系統。[/red]")
        raise typer.Exit(1)

    config = _get_config(config_path)

    from autonorm.tray import TrayApp

    def on_update(rms_db: float, gain_db: float, sys_vol_db: float, is_noise: bool) -> None:
        if tray_app:
            tray_app.update_stats(rms_db, gain_db)

    _engine = NormEngine(config=config, on_update=on_update)
    tray_app = TrayApp(engine=_engine, config=config)

    # 在背景執行引擎
    engine_thread = threading.Thread(target=_engine.start, daemon=True)
    engine_thread.start()

    console.print("[green]autonorm 已在系統托盤啟動（右鍵圖示可控制）。[/green]")

    # 前景執行托盤（阻塞直到使用者選擇結束）
    tray_app.run()

    _engine.stop()
    engine_thread.join(timeout=3)


@app.command()
def status(
    config_path: Optional[str] = typer.Option(None, "--config", "-c", help="設定檔路徑"),
):
    """顯示目前設定。"""
    config = _get_config(config_path)

    table = Table(title="autonorm 設定", show_header=True)
    table.add_column("參數", style="bold cyan")
    table.add_column("值", style="white")
    table.add_column("說明", style="dim")

    rows = [
        ("target_db",     f"{config.target_db:.1f} dBFS",  "目標 RMS 電平"),
        ("attack_ms",     f"{config.attack_ms:.0f} ms",    "大聲時降低增益速度"),
        ("release_ms",    f"{config.release_ms:.0f} ms",   "小聲時恢復增益速度"),
        ("max_boost_db",  f"+{config.max_boost_db:.1f} dB","最大增益補償上限"),
        ("max_cut_db",    f"{config.max_cut_db:.1f} dB",   "最大音量削減下限"),
        ("noise_gate_db", f"{config.noise_gate_db:.1f} dBFS","噪音閘門閾值"),
        ("samplerate",    f"{config.samplerate} Hz",        "取樣率"),
        ("blocksize",     str(config.blocksize),            "每次處理樣本數"),
    ]
    for name, val, desc in rows:
        table.add_row(name, val, desc)

    console.print(table)


@app.command()
def devices():
    """列出系統可用的音訊輸出設備。"""
    if sys.platform != "win32":
        console.print("[red]錯誤：autonorm 僅支援 Windows 系統。[/red]")
        raise typer.Exit(1)

    from autonorm.capture import list_loopback_devices

    devs = list_loopback_devices()
    table = Table(title="可用音訊輸出設備")
    table.add_column("索引", style="cyan", justify="right")
    table.add_column("設備名稱", style="white")
    table.add_column("聲道數", justify="right")

    for d in devs:
        table.add_row(str(d["index"]), d["name"], str(d["channels"]))

    console.print(table)


# ---------- config 子指令 ----------

@config_app.command("show")
def config_show(
    config_path: Optional[str] = typer.Option(None, "--config", "-c", help="設定檔路徑"),
):
    """顯示設定檔內容。"""
    # 複用 status 指令
    ctx = typer.Context(status)
    status(config_path=config_path)


@config_app.command("set")
def config_set(
    key: str = typer.Argument(help="設定欄位名稱（如 target_db）"),
    value: str = typer.Argument(help="新值"),
    config_path: Optional[str] = typer.Option(None, "--config", "-c", help="設定檔路徑"),
):
    """修改設定中的單一欄位。"""
    try:
        updated = cfg_module.set_value(key, value, config_path)
        console.print(f"[green]已更新 {key} = {getattr(updated, key)}[/green]")
    except (KeyError, ValueError) as e:
        console.print(f"[red]錯誤：{e}[/red]")
        raise typer.Exit(1)


@config_app.command("reset")
def config_reset(
    config_path: Optional[str] = typer.Option(None, "--config", "-c", help="設定檔路徑"),
):
    """重設設定檔為預設值。"""
    target = cfg_module.save(Config(), config_path)
    console.print(f"[green]已重設設定到預設值並儲存至 {target}[/green]")
