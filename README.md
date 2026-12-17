# go-kindle

把闲置 Kindle 变成一块安静的日常看板：时间、天气、农历、节气、倒计时，一眼可见。

默认位置为 **上海市静安区，静安寺附近**，默认生成 **600×800 黑白 PNG**。通过网页修改显示内容，服务器定时生成图片，Kindle 定时下载显示。服务器负责计算与绘图，Kindle 不需要安装 Python 或现代浏览器。

<p align="center"><img src="docs/preview.png" width="360" alt="go-kindle 600×800 看板预览，天气为明确标注的演示数据"></p>

> 上图天气是演示数据。布局参考仓库中的 [k.png](k.png)，实际天气由 Open-Meteo 获取；农历、节气与传统宜忌由 lunar_python 本地计算。

## 能做什么

- 时钟、公历、星期、农历、示意月相与本月日历。
- 当前天气、最高/最低温、体感、湿度、风速、日落，以及约未来 14 小时的气温与降雨概率。
- 降雨提示、传统宜忌、下一个节气、自定义日期倒计时、年度进度。
- 网页选择十六种看板模板，编辑并预览留言和日报报头，同时可设置地点、天气、刷新间隔、尺寸和旋转。
- 断网使用上次天气缓存，并标注缓存观测时间；从未获取过天气时明确显示离线，日期和农历正常工作。
- 直接运行、systemd 或 Docker 部署；KUAL 菜单启动与停止显示。
- Kindle 自动上报电量与充电状态，显示在看板右下角；未知或过期的电量明确标注。

电量上报面向单台 Kindle。经典看板的农历月相为示意图，宜忌仅作传统文化展示。

## 设备与运行环境

本项目面向这类组合设计：**已越狱并装有 KUAL 的 Kindle 第 8 代**，加上一台刷了 **Armbian 的玩客云（32 位 ARM）**。这些型号不是硬性要求：

| 组件 | 要求与替代方案 |
| --- | --- |
| 生成图片的服务器 | Python 3.10+、Pillow、中文字体；Linux / Windows / macOS 均可，NAS、树莓派、旧电脑均可替代 |
| Kindle 显示端 | 需能执行 shell，具有 `eips -g`、`lipc-set-prop`、curl 或 wget；附带安装方式使用越狱 + KUAL |
| 其他显示端 | 能读取 PNG 即可自行接入，不要求 Kindle 或 KUAL |
| 网络 | Kindle 能访问服务器；服务器获取天气时需访问 `api.open-meteo.com` |

基础款 Kindle 第 8 代常见分辨率为 600×800，但“第 8 代”也可能被用来描述其他型号。请以实际面板与固件为准；可以先在 Kindle SSH 中执行 `eips -i`（若支持）并查看 `eips` 帮助。不要直接假定所有 Kindle 都支持相同的显示命令。

项目已在开发环境验证图片生成与 HTTP 功能；**尚未在实际 Kindle 或玩客云上实机验证**。Dockerfile 使用支持 ARMv7 的 Debian bookworm，避免在小板上编译 Pillow；具体固件兼容性请按下文检查。

## 快速开始：直接运行

```bash
git clone https://github.com/newshanghai2006/go-kindle.git
cd go-kindle
```

### Armbian / Debian / Ubuntu，推荐玩客云使用

使用系统的 Pillow 二进制包，减少 32 位 ARM 安装时的编译开销。Debian bookworm 的系统 Pillow 9.4 也可运行本项目；`requirements.txt` 面向常规 pip 安装，要求 Pillow 10+。

```bash
sudo apt-get update
sudo apt-get install -y python3 python3-venv python3-pil fonts-wqy-microhei ca-certificates tzdata
python3 -m venv --system-site-packages .venv
.venv/bin/python -m pip install 'lunar_python>=1.4.8,<2'
.venv/bin/python -m dashboard
```

若系统 Python 低于 3.10，请先升级系统/Python，或使用下方 Docker 方式。

确认能正常运行后，可按[玩客云开机自启](#玩客云开机自启systemd)将这条命令交给 systemd 管理，退出 SSH 后继续运行，机器重启后自动启动。

### Windows / macOS / 其他 Python 环境

```bash
python -m venv .venv
# Linux / macOS
source .venv/bin/activate
# Windows PowerShell 改用：.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m dashboard
```

默认使用项目根目录下的 `font.ttf`，Docker 镜像也会包含该文件。可通过配置 `font_path` 指定其他中文 `.ttf` / `.ttc` / `.otf` 文件；相对路径按项目根目录解析，不受启动目录影响。`font_path` 留空时可通过环境变量 `DASHBOARD_FONT` 指定字体，否则优先使用 `font.ttf`。字体缺失时会继续查找系统中文字体：Windows 微软雅黑、macOS 苹方，Linux 可安装 `fonts-wqy-microhei` 或 `fonts-noto-cjk`。

启动后访问：

- 设置与预览：`http://服务器IP:8092/`
- Kindle 图片：`http://服务器IP:8092/dashboard.png`
- 运行状态：`http://服务器IP:8092/healthz`

第一次启动即使天气无法联网也能显示页面。网页点击“保存并生成”后，配置保存在 `data/config.json`，新图片通常在数秒内产生；天气请求最长等待约 12 秒。服务启动后会自动周期运行。

服务默认监听 `0.0.0.0:8092`，方便局域网访问。仅本机使用时加 `--host 127.0.0.1`。仅在可信家庭网络使用；若通过代理向外提供访问，应配置 HTTPS 与访问控制。

### 生成一张图片，不启动服务

```bash
# 使用演示天气，完全不访问天气服务，图中会标明“演示数据”
python -m dashboard --demo --render preview.png

# 获取真实天气；失败时使用缓存或离线占位
python -m dashboard --render today.png

# 自定义路径、端口
python -m dashboard --config ./data/config.json --data-dir ./data --port 8090
```

## Docker：包含中文字体，兼顾 ARMv7

```bash
docker compose up -d --build
docker compose logs -f
```

旧版 Compose 可改用 `docker-compose`。`compose.yaml` 在本机架构上构建，不依赖预先发布的镜像；支持 Docker 的 ARMv7、ARM64 和 x86_64 主机可用相同文件构建。可用 `uname -m` 确认架构，玩客云常见为 `armv7l`。

配置、天气缓存、最后生成的 PNG 存在 Docker 命名卷 `dashboard-data` 内，普通重启/重新构建不会清除。`docker compose down -v` 会删除该数据卷。

镜像以非 root 用户运行。若改成主机目录挂载，请保证该目录对容器 UID 10001 可写。查看配置示例：

```bash
docker compose exec go-kindle cat /app/data/config.json
```

配置文件在首次通过网页保存后创建；未保存时使用程序默认值。容器内的字体路径应指向容器文件系统，不能直接填写宿主机字体路径。

### 设置管理令牌（可选）

默认家庭局域网免登录。设置 `DASHBOARD_ADMIN_TOKEN` 后，读取/修改配置、手动刷新和电量上报需要令牌；图片与健康状态仍可直接读取。Kindle 下载图片无需令牌，上报电量时需在扩展 `config.sh` 的 `ADMIN_TOKEN` 中填写同一个令牌。

```bash
# Linux / macOS
export DASHBOARD_ADMIN_TOKEN='replace-with-a-long-random-string'
python -m dashboard
```

PowerShell 使用 `$env:DASHBOARD_ADMIN_TOKEN='your-random-token'`。令牌请使用随机 ASCII 字符串。Docker 可在未纳入 Git 的 `.env` 中设置 `DASHBOARD_ADMIN_TOKEN=your-random-token`，然后重新创建容器。网页输入令牌并点击“载入设置”；令牌仅存入当前浏览器标签页的 sessionStorage。

## Kindle：安装 KUAL 扩展

### 1. 先确认图片可用

让 Kindle 与服务器接入同一局域网。用另一台电脑打开 `http://服务器IP:8092/dashboard.png`，确认能看到图片，实际尺寸与屏幕方向相符。

旧 Kindle 的 HTTPS/TLS 支持可能有限，家庭网络建议直接通过 HTTP 获取图片，避免多余重定向、登录页面或证书兼容问题。使用路由器 DHCP 地址保留，避免服务器 IP 改变。

### 2. 复制扩展与修改地址

将仓库 `kindle/go-kindle` **整个文件夹**复制到 Kindle 的：

```text
/mnt/us/extensions/go-kindle/
  config.xml
  menu.json
  config.sh
  start.sh
  stop.sh
  dashboard.sh
  battery.sh
```

编辑其中的 `config.sh`：

```sh
DASHBOARD_URL='http://192.168.1.100:8092/dashboard.png'
REFRESH_SECONDS=300
FULL_CLEAR=1
# 服务器设置了 DASHBOARD_ADMIN_TOKEN 时，在此填写同一个令牌
ADMIN_TOKEN=''
```

把 `192.168.1.100` 替换成服务器的真实局域网 IP；不要使用 `localhost`。脚本保存为 **UTF-8、LF 换行**，不要带 BOM。菜单通过 `sh` 调用，通常无需在 Kindle 的 FAT 分区设置可执行权限。

### 3. 启动与停止

打开 KUAL，点击 **Start dashboard**。重复启动会检查进程，避免多份循环同时运行。

停止时打开 KUAL 点击 **Stop dashboard**；若全屏画面遮挡操作，可通过 SSH 执行：

```sh
sh /mnt/us/extensions/go-kindle/stop.sh
```

停止后可按 Home/电源键返回系统界面，具体取决于固件。脚本在正常退出、TERM/INT/HUP 时恢复 `preventScreenSaver`；不会关闭 `powerd` 服务。若断电或强制杀死导致状态未恢复，再执行一次停止脚本。此扩展不修改开机脚本；Kindle 重启后需重新从 KUAL 启动。

工作时会请求 `com.lab126.powerd preventScreenSaver=1` 以保持显示和轮询。若固件不支持该属性，脚本会写日志并退出，需按该固件的实际机制适配，不能保证跨型号通用。保持唤醒会增加耗电，长期做看板建议供电；本项目没有深度休眠唤醒方案。

### 刷新和掉线行为

- 服务器：默认 **300 秒生成图片**，**30 分钟请求天气**。
- Kindle：默认 **300 秒下载图片**。三个周期独立；时钟显示图片生成时间，并非逐分钟跳动的实时钟。设备与服务器的轮询相位可能叠加延迟。
- 如需分钟级显示，将网页画面间隔和 `config.sh` 都设为 `60`，天气周期仍可保持 30 分钟。频繁刷屏、持续 Wi-Fi 与保持唤醒会增加耗电。
- 下载超时、HTTP 错误、空文件或非 PNG 响应会保留上次画面；下一轮自动重试。
- 默认每次成功下载后先 `eips -c` 清屏，再 `eips -g` 显示，以减少残影；可设 `FULL_CLEAR=0` 减少闪烁，但是否局部刷新由设备固件决定。
- 图片经过 PNG 文件头检查，使用 **8 位灰度 PNG**。原有模板使用黑白两级，新灰度模板使用 16 级灰阶，实际显示效果取决于设备屏幕和刷新模式。

日志在 `/mnt/us/extensions/go-kindle/dashboard.log`，仅异常时写入详细信息。`frame.png` 是最近下载的图片；`run.lock/pid` 记录进程。

### Kindle 电量与充电状态

看板右下角显示 Kindle 本机的电量，例如 `电量 78%`；正在充电时显示 `充电 78%`。原页脚短句保留在电量左侧，长内容按可用空间缩小或截断。

服务器无法直接读取 Kindle 电池。扩展在**每次下载图片之前**执行以下流程：

1. 使用 `lipc-get-prop com.lab126.powerd battLevel` 读取电量，使用 `isCharging` 读取充电状态。
2. 若系统属性不可用，尝试 `/sys/class/power_supply/*/capacity` 和对应的 `status`。
3. 通过 `POST /api/battery` 上报。服务器完成一次不请求天气的图片生成后返回，Kindle 再下载新图片，因此无需等到下一次定时刷新才能显示此次电量。

电量显示规则：

- 未上报或无法读取时显示 `电量 --`，不会填入虚构的百分比。
- 最后一次上报超过 **30 分钟**，下一次生成图片时改为 `电量 --`；恢复上报后自动显示新值。
- 电量存在服务器内存中，服务重启后等待下一次 Kindle 上报。`/healthz` 的 `battery` 字段提供百分比、充电状态、上报时间戳与是否过期。
- 上报失败仍会继续下载图片，不会因为缺少电量数据而停止整个看板。
- 一个服务对应一台 Kindle；多台设备同时上报时，显示最后一次上报的设备电量。

默认上报地址从 `DASHBOARD_URL` 自动推导：`http://服务器IP:8092/api/battery`。使用反向代理或自定义图片路径时，可在 `config.sh` 中单独填写 `BATTERY_URL='http://你的地址/api/battery'`。上报令牌使用 `ADMIN_TOKEN`，不要放进 URL。

**已有安装如何更新：**

1. 更新玩客云上的项目代码，然后执行 `sudo systemctl restart go-kindle.service`；Docker 部署则重新构建并启动容器。
2. 在 Kindle 的 KUAL 中停止旧看板，将新版 `dashboard.sh` 和新增的 `battery.sh` 复制到 `/mnt/us/extensions/go-kindle/`，保留现有 `config.sh` 中的服务器 IP 与刷新设置。
3. 若服务器设置了管理令牌，在 `config.sh` 中新增 `ADMIN_TOKEN='与服务器相同的令牌'`；未设置时可以省略或留空。
4. 重新启动 KUAL 看板，首次成功上报后的画面即会显示电量。

如仍显示 `电量 --`，在 Kindle SSH 中检查：

```sh
lipc-get-prop com.lab126.powerd battLevel
lipc-get-prop com.lab126.powerd isCharging
cat /mnt/us/extensions/go-kindle/dashboard.log
```

若属性与 sysfs 电池接口均不可用，需要按具体固件适配读取方式。若日志显示上报失败，核对服务器是否已更新、`ADMIN_TOKEN` 是否一致，以及 wget 是否支持 `--post-data` / `--header`；也可使用该固件可用的 curl。当前实现已做接口与脚本模拟验证，Kindle 电池接口仍需实机确认。

## 模板与留言

在设置页的「显示模板」里点击缩略图，输入留言，再点「预览看板」。选择「桌上日报」时可以编辑「日报报头」，留空时显示「家庭看板」。预览使用服务器已保存的地点、尺寸、字体和模块开关。点击「保存并生成」后，Kindle 会在下次下载图片时显示新模板。

| 经典看板 | 居中大钟 | 分栏数码钟 | 双留言卡 | 右侧大钟 |
| --- | --- | --- | --- | --- |
| ![经典看板](dashboard/static/templates/classic.png) | ![居中大钟](dashboard/static/templates/centered.png) | ![分栏数码钟](dashboard/static/templates/split.png) | ![双留言卡](dashboard/static/templates/cards.png) | ![右侧大钟](dashboard/static/templates/focus.png) |
| 原有天气曲线、宜忌、节气、倒计时和年度进度 | 大钟居中，横排天气和大字留言 | 左侧数码钟，右侧七日列表 | 横排天气和两张独立留言卡 | 大日期在左，大钟和电量在右 |

| 桌上日报 | 留白表盘 | 黑白便签 |
| --- | --- | --- |
| ![桌上日报](dashboard/static/templates/gazette.png) | ![留白表盘](dashboard/static/templates/dial.png) | ![黑白便签](dashboard/static/templates/ink.png) |
| 报头、七日高低温曲线、节气和年度进度 | 指针时钟、三日天气和简短留言 | 白字黑底的大便签，下方排列七日天气 |

| 雾窗时钟 | 天气色带 | 日历拼贴 | 夜读时钟 |
| --- | --- | --- | --- |
| ![雾窗时钟](dashboard/static/templates/mist.png) | ![天气色带](dashboard/static/templates/weather_band.png) | ![日历拼贴](dashboard/static/templates/calendar_tiles.png) | ![夜读时钟](dashboard/static/templates/night.png) |
| 渐层大钟、五日天气和浅灰留言卡 | 用横条对比七日高低温范围 | 突出当天日期，搭配整月日历和四日天气 | 深灰底、白字时钟和三日天气 |

| 家庭网格 | 温度轨迹 | 信息时间线 | 灰阶杂志 |
| --- | --- | --- | --- |
| ![家庭网格](dashboard/static/templates/family_grid.png) | ![温度轨迹](dashboard/static/templates/thermo.png) | ![信息时间线](dashboard/static/templates/timeline.png) | ![灰阶杂志](dashboard/static/templates/paper.png) |
| 四张信息卡同时显示天气、日期、农历和留言 | 用温度范围条表现七日高低温与当前天气 | 用垂直节点组织时间、天气预报和农历 | 报纸式标题、天气主卡、七日预报和深色留言区 |

各款留言模板都支持多行文字、天气预报、农历和 Kindle 电量。新增四款模板使用 16 级灰度表现卡片、渐变、温度条和深色信息区。留言区域会根据可用空间缩小字号和换行。双留言卡的第二条留言显示在右侧卡片，切换模板时会保留其内容。经典看板关闭天气、宜忌或年度进度后，相应位置显示留言。各版式都可设置常驻的页脚短句。缩略图使用演示数据，实际画面使用服务器获取的预报与 Kindle 上报的电量。

已经部署的玩客云可更新服务器代码并重启 `go-kindle.service`。新版继续向 Kindle 提供原来的 `/dashboard.png` 地址，现有配置首次启动时默认选中经典看板。

## 定制内容

优先使用网页设置。也可在停服时把 `config.example.json` 复制到 `data/config.json` 后修改并重启；运行期间手动编辑文件不会自动重载，请使用网页/API。字段如下：

| 字段 | 默认值 | 说明 |
| --- | --- | --- |
| `location` | 上海 · 静安区 | 顶部显示名称；修改名称不自动地理编码 |
| `latitude` / `longitude` | 31.229 / 121.448 | WGS84 坐标，静安寺附近；更换天气位置须修改这两项 |
| `timezone` | Asia/Shanghai | IANA 时区，影响日期、时钟和天气时刻 |
| `width` / `height` | 600 / 800 | 先按此尺寸缩放；宽 300–2400，高 400–3200；建议保持 3:4 比例 |
| `rotation` | 0 | 顺时针 0 / 90 / 180 / 270；90/270 时最终 PNG 宽高互换 |
| `refresh_seconds` | 300 | 服务器图片生成周期，60–86400 秒 |
| `weather_refresh_minutes` | 30 | 天气请求周期，10–1440 分钟；获取失败至少等待 60 秒再试，实际随画面周期检查 |
| `font_path` | font.ttf | 默认项目根目录字体；相对路径按项目根目录解析，留空自动查找 |
| `show_weather` | true | 控制天气预报和天气请求。关闭后经典版天气区显示留言，其他版式标注天气已关闭 |
| `show_lunar` | true | 显示农历与示意月相 |
| `show_almanac` | true | 控制经典版的宜忌与节气，以及桌上日报的节气 |
| `show_year_progress` | true | 控制经典版和桌上日报的年度进度 |
| `countdown_title` | 新年 | 自定义倒计时名称 |
| `countdown_date` | 空 | `YYYY-MM-DD`；空表示下一年元旦；过去日期显示“天前” |
| `template` | classic | `classic`、`centered`、`split`、`cards`、`focus`、`gazette`、`dial`、`ink`、`mist`、`weather_band`、`calendar_tiles`、`night`、`family_grid`、`thermo`、`timeline`、`paper` |
| `gazette_title` | 家庭看板 | 桌上日报的报头，最多 24 个字符，留空时使用默认文字 |
| `message` | 保持好奇，认真生活。 | 主留言，支持换行，最多 120 字符。经典版用作模块关闭时的寄语 |
| `message_secondary` | 空 | 双留言卡的右侧留言，支持换行，最多 120 字符 |
| `footer` | 今日事，今日毕。 | 位于电量左侧的页脚短句，长内容自动缩小/截断 |

服务器使用 Pillow 生成图片。短句与宜忌会根据可用空间缩小或截断。版式按来源位于 [dashboard/render.py](dashboard/render.py)、[dashboard/layouts.py](dashboard/layouts.py) 和 [dashboard/original_layouts.py](dashboard/original_layouts.py)。

### HTTP API

```text
GET  /                 设置与预览
GET  /dashboard.png    最近生成的图片，支持 ETag / If-None-Match
GET  /healthz          渲染与天气状态；有可用画面且渲染正常时返回 200
GET  /api/config       当前配置
PUT  /api/config       局部更新 JSON 配置，并排队生成
POST /api/preview      用模板、报头和留言草稿生成 PNG
POST /api/refresh      排队重新生成，仍遵循天气缓存周期
POST /api/battery      上报电量与充电状态，并完成图片生成
```

天气离线但本地画面生成成功时 `/healthz` 仍返回 200，检查 `weather_available` / `weather_stale` 可区分天气状况。没有图片或渲染异常时返回 503。

```bash
curl -X PUT http://127.0.0.1:8092/api/config \
  -H 'Content-Type: application/json' \
  -H 'Authorization: Bearer 你的管理令牌' \
  -d '{"location":"上海 · 静安区","footer":"今天也要好好生活。"}'
```

未设置令牌时可省略 Authorization。非法字段、错误类型、越界坐标等会返回错误，旧配置不会被覆盖。保存配置与生成 PNG 均采用临时文件加原子替换。

预览接口接收 `template`、`gazette_title`、`message`、`message_secondary` 中需要预览的字段。配置管理令牌后，预览也需要携带令牌。预览使用天气缓存，首次切换到预报模板并保存时，服务器会在正常刷新中补齐预报数据。

电量接口同样使用可选的 `Authorization: Bearer ...`，JSON 内容为 `{"percent":78,"charging":true}`：`percent` 必须是 0–100 的整数；`charging` 可为布尔值或 `null`，也可省略。此处的 78 仅是协议示例，Kindle 脚本上报实际读数。响应成功时新图片已包含本次上报；该接口不会主动请求天气数据。

## 玩客云开机自启：systemd

适用于使用 systemd 的 Armbian / Debian / Ubuntu。在玩客云的 SSH 终端中操作。以下步骤把已经能运行的 `.venv/bin/python -m dashboard` 注册为系统服务，保留当前项目目录、虚拟环境和 `data/` 下的配置，并继续使用根目录的 `font.ttf`。默认通过 `8092` 端口访问。

### 1. 确认项目目录与启动命令

先进入玩客云上实际的项目目录，例如 `/root/go-kindle` 或 `/opt/go-kindle`，将下面第一行替换为你的路径：

```bash
cd /你的实际目录/go-kindle
pwd
.venv/bin/python -m dashboard
```

用浏览器访问 `http://玩客云IP:8092/` 确认正常，然后按 **Ctrl+C** 停止前台进程，再安装服务，避免旧进程占用端口。若此前使用 `nohup`、其他终端或 Docker 启动过同一端口的服务，也应先停止对应实例。

systemd 不会执行终端里的 `source .venv/bin/activate`，所以服务中使用虚拟环境 Python 的**绝对路径**，并设置 `WorkingDirectory`，确保 `-m dashboard` 能找到项目模块，数据写入同一个 `data/` 目录。

### 2. 在当前项目目录生成服务文件

保持位于上一步的 `go-kindle` 目录，把下面整段复制到同一个终端执行。脚本会记录实际目录和当前用户名；如果当前以 root 登录，服务也以 root 运行。如果希望使用普通用户运行，请以拥有该项目和 `data/` 写入权限的普通用户执行这段命令。

```bash
DASHBOARD_DIR="$(pwd -P)"
DASHBOARD_USER="$(id -un)"

sudo tee /etc/systemd/system/go-kindle.service > /dev/null <<EOF
[Unit]
Description=go-kindle e-ink dashboard
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=${DASHBOARD_USER}
WorkingDirectory="${DASHBOARD_DIR}"
Environment=PYTHONUNBUFFERED=1
Environment=DASHBOARD_HOST=0.0.0.0
Environment=DASHBOARD_PORT=8092
EnvironmentFile=-/etc/go-kindle.env
ExecStart="${DASHBOARD_DIR}/.venv/bin/python" -m dashboard
Restart=on-failure
RestartSec=5
TimeoutStopSec=20

[Install]
WantedBy=multi-user.target
EOF
```

这里 `<<EOF` 会在生成文件时替换目录和用户名。不要给 `EOF` 添加引号，也不要把 `.venv/bin/python` 改成依赖终端 PATH 的 `python`。如果以 root 登录且系统没有 `sudo`，去掉这些命令开头的 `sudo` 即可。

服务文件生成后可查看，确认 `WorkingDirectory` 和 `ExecStart` 对应玩客云上的真实路径：

```bash
sudo cat /etc/systemd/system/go-kindle.service
```

### 3. 立即启动并启用开机自启

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now go-kindle.service
sudo systemctl status go-kindle.service --no-pager -l
```

看到 `Active: active (running)` 表示已在后台运行。`enable --now` 同时启用开机启动并立即启动服务，关闭 SSH 窗口后仍会继续运行。异常退出时，systemd 会在 5 秒后尝试重启。

核对自启与运行状态，再检查 HTTP 服务：

```bash
systemctl is-enabled go-kindle.service
systemctl is-active go-kindle.service
.venv/bin/python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8092/healthz', timeout=5).read().decode())"
```

前两条命令正常应分别输出 `enabled` 和 `active`；健康检查 JSON 中应有 `"ok": true`。浏览器访问 `http://玩客云IP:8092/`，Kindle 的地址填写 `http://玩客云IP:8092/dashboard.png`。

### 4. 日常管理与更新

```bash
# 查看最近 100 行日志
sudo journalctl -u go-kindle.service -n 100 --no-pager

# 持续查看日志，按 Ctrl+C 只退出日志查看，不会停止服务
sudo journalctl -u go-kindle.service -f

# 重启 / 停止 / 启动
sudo systemctl restart go-kindle.service
sudo systemctl stop go-kindle.service
sudo systemctl start go-kindle.service

# 取消开机自启并立即停止
sudo systemctl disable --now go-kindle.service
```

更新代码时，进入项目目录执行：

```bash
git pull --ff-only
sudo systemctl restart go-kindle.service
```

如果修改了 `.service` 文件，需要先执行 `sudo systemctl daemon-reload`，再重启服务。只修改网页设置时不需要重启；直接编辑 `data/config.json` 或替换 `font.ttf` 后需重启，使新内容生效。更新依赖时按前面的安装方式更新，32 位 ARM 推荐继续使用系统 Pillow。

### 5. 可选：设置管理令牌与环境变量

前台终端中 `export` 的变量不会自动传给 systemd 服务。需要令牌或自定义监听地址时，可编辑服务会读取的环境文件：

```bash
sudo touch /etc/go-kindle.env
sudo chmod 600 /etc/go-kindle.env
sudo nano /etc/go-kindle.env
```

示例内容如下，按需填写；不需要写 `export`：

```ini
DASHBOARD_PORT=8092
DASHBOARD_HOST=0.0.0.0
DASHBOARD_ADMIN_TOKEN=replace-with-a-long-random-ascii-token
```

保存后执行 `sudo systemctl restart go-kindle.service`。该环境文件中的值优先于上面服务文件的 `Environment=` 默认值。字体可直接在网页配置中设置；默认使用项目根目录的 `font.ttf`。

### 服务无法启动时

先运行 `sudo journalctl -u go-kindle.service -n 100 --no-pager` 查看具体原因：

| 提示或现象 | 检查方法 |
| --- | --- |
| `Address already in use` / 端口被占用 | 停止之前手动启动或 Docker 中的实例；可用 `sudo ss -ltnp 'sport = :8092'` 查占用 |
| `203/EXEC` | 确认 `ExecStart` 中的虚拟环境 Python 存在、可执行，且虚拟环境是在这台 Linux 机器上创建的 |
| `200/CHDIR` | 确认 `WorkingDirectory` 存在，服务用户可以进入该目录 |
| `Permission denied` | 确认服务用户可读取项目与字体，并可写入项目 `data/` 目录 |
| `No module named dashboard` | 确认工作目录为包含 `dashboard/` 的项目根目录 |
| 不断失败后停止重试 | 修复日志中的问题，再执行 `sudo systemctl reset-failed go-kindle.service` 和 `sudo systemctl start go-kindle.service` |

项目目录改变后，需要重新生成服务文件。不要直接移动已有 `.venv`；迁移目录时在新位置重新创建虚拟环境并安装依赖。

### 可选：独立服务用户与标准目录部署

仓库中的 [`deploy/go-kindle.service`](deploy/go-kindle.service) 是另一种部署方式：固定项目路径 `/opt/go-kindle`、独立用户 `kindle-dashboard`、数据目录 `/var/lib/go-kindle`。已经完成上面的当前目录部署时，无需再执行此方案。

如果选择此模板，先将项目放在 `/opt/go-kindle` 并在该目录创建 `.venv`、安装依赖，然后从 `/opt/go-kindle` 执行：

```bash
sudo useradd --system --no-create-home --shell /usr/sbin/nologin kindle-dashboard
sudo cp deploy/go-kindle.service /etc/systemd/system/go-kindle.service
sudo systemctl daemon-reload
sudo systemctl enable --now go-kindle.service
```

此模板使用 `StateDirectory=go-kindle` 自动创建 `/var/lib/go-kindle`，**不会自动读取或迁移项目 `data/` 中的旧配置**。如需保留旧设置，停服后将旧 `data/config.json` 复制到 `/var/lib/go-kindle/config.json`，并将其所有者设为 `kindle-dashboard:kindle-dashboard`，再启动服务。字体仍默认读取 `/opt/go-kindle/font.ttf`。

`/opt/go-kindle` 和虚拟环境需对服务用户可读/可执行。此模板同样读取 `/etc/go-kindle.env`，并启用了 `ProtectHome=true`，因此项目、虚拟环境和字体应放在 `/opt/go-kindle` 等服务可访问的目录中。

## 常见问题

**天气一直离线？** 检查服务器能否访问 `https://api.open-meteo.com/v1/forecast`，以及系统时钟、DNS、CA 证书和网络限制。可在 `/healthz` 查看 `weather_error`。更换坐标后不会复用旧地点天气。免费天气接口有使用限制；默认缓存周期适合家庭看板，请不要高频请求。

**中文是方框或启动提示找不到字体？** 安装中文字体，或设置 `font_path` / `DASHBOARD_FONT`。只安装 DejaVu 等西文字体不能显示中文。

**Kindle 白屏、报 image format 错误？** 核对实际屏幕尺寸、旋转方向与 `eips -g` 支持情况，先通过 SSH 手动执行 `eips -g /mnt/us/extensions/go-kindle/frame.png`；查看扩展日志。若固件的 eips 不能显示 PNG，需要自行替换为该机型可用的显示工具。

**KUAL 没出现菜单？** 确认目录层级为 `extensions/go-kindle/menu.json`，不是多嵌套一层；重新打开 KUAL。确认脚本为 LF 换行。

**有画面但不刷新？** 查看 `dashboard.log`，确认 Wi-Fi 保持连接，服务器地址正确，设备没有进入深度休眠，`preventScreenSaver` 调用成功。Kindle 休眠后墨水画面仍在，并不代表下载进程还在运行。

**时钟为什么慢几分钟？** 显示的是生成时间。服务器图片周期和 Kindle 下载周期都可能产生延迟；两端设为 60 秒可降低延迟，但不保证整分钟同步。

**气温曲线为什么空了？** 断网超过缓存的预报时间窗后，不会把过去的数据当作未来展示；缓存状态会提示重新联网。

**是否要一直插电？** 墨水屏保留图像不耗刷新电，但 Wi-Fi、处理器和禁止休眠会耗电。长期使用建议供电，实际续航取决于机器、电池状态和刷新频率。

## 开发与验证

```bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m dashboard --demo --render preview.png
sh -n kindle/go-kindle/start.sh
sh -n kindle/go-kindle/stop.sh
sh -n kindle/go-kindle/dashboard.sh
sh -n kindle/go-kindle/battery.sh
```

测试不依赖天气服务，覆盖配置校验与持久化、黑白 PNG 与旋转、离线缓存与地点隔离、HTTP 接口和令牌控制、电量上报与过期、Kindle 属性读取与 sysfs 回退。GitHub Actions 对 Python 3.10、3.12、3.14 执行同一组验证；这不替代 Kindle/ARM 实机测试。

```text
dashboard/           HTTP 服务、天气缓存、绘图、网页设置
kindle/go-kindle/   KUAL 扩展与轮询脚本
deploy/             systemd 示例
tests/              无网络依赖的单元/HTTP 测试
docs/preview.png    带演示数据标识的实际渲染样例
config.example.json 默认配置示例
k.png               用户提供的版式参考图
```

天气来自 [Open-Meteo](https://open-meteo.com/)（天气数据按其标注的 CC BY 4.0 条款，免费托管 API 通常面向非商业使用并受限额约束；商业用途请核对其最新服务条款）。农历来自 [lunar_python](https://github.com/6tail/lunar-python)（MIT），绘图使用 [Pillow](https://python-pillow.github.io/)（HPND）。本项目代码采用 [MIT License](LICENSE)；`k.png` 为用户提供的参考素材，相关权利归原权利人。
