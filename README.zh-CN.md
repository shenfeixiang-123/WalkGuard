# WalkGuard · 夜归安全陪伴

[English](README.md) | **简体中文**

帮助大学生天黑后安全走回家的 Web 应用：规划更安全的步行路线；陪伴模式在异常时主动确认、并自动通知信任联系人；一键 SOS；假来电脱身；和已认证的同学结伴同行。

**演示视频**：<https://youtu.be/7EoLuPutSL8>（英文解说，约 2 分钟）

伯明翰大学 Human-Computer Interaction 课程 · **Group 36**：Yuchen Zhang、Xinyue Wang、Yiran Zhang、Feixiang Shen、Zerong Zhang

## 功能

- **更安全的路线**：多条步行路线按街头犯罪（police.uk）、路灯照明（OpenStreetMap）和用时比较，附治安地图、灯光优先路线和沿途安全点。
- **陪伴模式**：实时位置只共享给选定的联系人；停下不走、偏离路线或失去响应时，App 会问「你还好吗？」，60 秒没有回应就通知联系人。另有失联和低电量提醒。
- **SOS**：长按 2 秒报警，联系人立即收到位置；报警页可直接拨打 999。
- **假来电**：逼真的来电界面和预录语音。
- **结伴同行**：匹配同路的已认证学生。
- 日间 / 夜间主题、中英双语，按手机尺寸设计（可在 Chrome 手机模式中演示）。

## 技术栈

Vue 3 + Vite + TypeScript · MapLibre GL（OpenFreeMap）· Python FastAPI · SQLite

## 快速开始

需要 **Python 3.10+** 和 **Node.js 20+**。

```bash
git clone https://github.com/shenfeixiang-123/WalkGuard.git
cd WalkGuard
./start-mac.command        # macOS（第一次先运行 chmod +x start-mac.command）
start-windows.bat          # Windows
```

脚本会自动安装依赖、构建前端并打开 <http://127.0.0.1:8000>，按 `Ctrl + C` 停止。

<details>
<summary>手动启动</summary>

```bash
python3 -m venv .venv && source .venv/bin/activate   # Windows：.venv\Scripts\activate
pip install -r backend/requirements.txt
cd frontend && npm install && npm run build && cd ..
python run.py              # --rebuild 重新构建 · --reset 重置演示数据 · --no-open 不打开浏览器
```
</details>

## 演示账号

密码都是 `WalkGuard2026`（登录页可一键登录）。

| 邮箱 | 角色 |
|---|---|
| emily@bham.ac.uk | 学生（主角） |
| mum@bham.ac.uk | 信任联系人 |
| alex@bham.ac.uk | 室友，一直在共享行程 |
| jack@bham.ac.uk | 正在找同伴的同学 |

小技巧：普通窗口登录 Emily、无痕窗口登录 Mum，可以同时看到两端的效果。

## 配置与测试

| 变量 | 默认值 | 作用 |
|---|---|---|
| `WALKGUARD_DB` | `data/walkguard.db` | 数据库文件 |
| `WALKGUARD_DEMO` | `1` | 设为 `0` 时隐藏演示账号 |

```bash
cd backend && pytest        # 后端测试
```

## 目录结构

```
backend/    FastAPI 后端、SQLite 表结构、演示数据、测试
frontend/   Vue 前端（页面、组件、多语言、样式）
tools/      假来电语音切分脚本、录制演示视频用的舞台页
docs/       详细功能说明
run.py      构建并启动
```

完整的功能说明、常见问题和演示流程见 [docs/GUIDE.zh-CN.md](docs/GUIDE.zh-CN.md)。

## 数据来源与致谢

- 地图与地点：© [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors（ODbL）；矢量地图来自 [OpenFreeMap](https://openfreemap.org)；路线来自 OSRM 和 Valhalla；路灯与安全点来自 Overpass；地点搜索来自 Nominatim。
- 犯罪数据：[police.uk](https://data.police.uk)，Open Government Licence v3.0。
- 邮编查询：[postcodes.io](https://postcodes.io)。Contains OS data © Crown copyright and database right；Contains Royal Mail data © Royal Mail copyright and database right；Source: Office for National Statistics, Open Government Licence v3.0。
- 天气与日落：[Open-Meteo](https://open-meteo.com)（CC BY 4.0）。
- 假来电语音与演示视频配音：[ElevenLabs](https://elevenlabs.io)（免费版，仅用于非商业课程作业）。
- 字体：Plus Jakarta Sans（SIL OFL）；图标：lucide（ISC）。

WalkGuard 是课程作业原型，不是紧急服务。遇到危险请直接拨打 999。
