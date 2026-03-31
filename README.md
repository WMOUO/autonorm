# autonorm

**Windows 動態音量正規化工具** — 自動平衡播放音訊的大小聲。

播放影片時，不同說話者的音量差異很大（例如廣告突然很大聲、主持人講話很小聲），autonorm 透過即時監測系統音訊並動態調整 Windows 主音量，讓所有聲音維持在舒適的音量範圍。

---

## 運作原理

```
系統音訊輸出（WASAPI Loopback）
       ↓
   RMS 電平分析
       ↓
  噪音閘門（靜音不放大）
       ↓
  AGC 自動增益控制
  （attack/release 平滑）
       ↓
  調整 Windows 主音量
```

- **大聲的訊號**：快速降低系統音量（attack）
- **小聲的訊號**：緩慢恢復系統音量（release）
- **靜音段**：噪音閘門阻止不必要的音量放大

---

## 系統需求

- Windows 10 / 11
- Python 3.10+
- 不需安裝額外驅動

---

## 安裝

```bash
pip install autonorm
```

或從原始碼安裝：

```bash
git clone https://github.com/your-username/autonorm.git
cd autonorm
pip install -e .
```

---

## 使用方式

### 命令列（CLI）

```bash
# 開始正規化，顯示即時音量 bar
autonorm start

# 靜默模式（不顯示 UI）
autonorm start --no-display

# 系統托盤模式（右鍵圖示可控制）
autonorm tray

# 顯示目前設定
autonorm status

# 列出音訊設備
autonorm devices
```

### 設定管理

```bash
# 顯示設定
autonorm config show

# 修改目標電平
autonorm config set target_db -18

# 修改 attack 速度（毫秒）
autonorm config set attack_ms 50

# 重設為預設值
autonorm config reset
```

### Python API

```python
from autonorm.config import load
from autonorm.engine import NormEngine

config = load()  # 載入設定
engine = NormEngine(config=config)
engine.start()   # 阻塞直到 stop() 被呼叫
```

---

## 設定說明

設定檔位置：`~/.autonorm/config.yaml`（或目前目錄的 `config.yaml`）

| 參數 | 預設值 | 說明 |
|------|--------|------|
| `target_db` | `-20.0` | 目標 RMS 電平（dBFS） |
| `attack_ms` | `100` | 大聲時降低增益速度（毫秒），越小越快 |
| `release_ms` | `800` | 小聲時恢復增益速度（毫秒），越大越平滑 |
| `max_boost_db` | `12.0` | 最大增益補償上限（dB） |
| `max_cut_db` | `-30.0` | 最大音量削減下限（dB） |
| `noise_gate_db` | `-55.0` | 噪音閘門閾值（dBFS） |
| `samplerate` | `44100` | 取樣率（Hz） |
| `blocksize` | `2048` | 每次處理樣本數 |

---

## 開發

```bash
# 安裝開發依賴
pip install -e ".[dev]"

# 執行測試
pytest

# 執行特定測試
pytest tests/test_agc.py -v
```

---

## 授權

MIT License
