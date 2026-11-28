# Muse on Waveshare ESP32-S3-Touch-AMOLED-1.75C

## 当前安装

- 上游源码：`muse-gadget-sdk/`，提交 `e17081a45941415d483642dbe21c2a2e6ef85a13`。
- 固件：官方 GitHub Pages 的 `muse-waveshare-s3-175c`，版本 `999.0.0+e17081a`。
- 本次使用官方 CI 预编译固件；尚未安装 ESP-IDF 或进行本机构建。
- USB：COM3；实测 ESP32-S3 rev 0.2、32 MB Flash、8 MB PSRAM。
- 固件清单和 SHA256：`firmware/muse-waveshare-s3-175c/`。
- 启动日志：`logs/first-boot.txt`。显示、触摸、ES8311/ES7210 音频初始化完成；配对广告名 `MuseGadget-0B7A2C`。
- 原厂固件和配置已清除。未启用安全启动、Flash 加密或烧写 eFuse。

## Token 和手机配对

在本目录 PowerShell 运行：

```powershell
.\.venv\Scripts\pythonw.exe .\scripts\configure-token.py
```

在本机遮蔽输入窗口粘贴 `mgst_` 开头的 SDK Token。脚本只发给 COM3，不将 Token 写入源码、日志或聊天；设备将其保存在 NVS。`token-setup-result.json` 仅记录是否成功。官方固件的 NVS 未启用加密。

手机 Muse App：Settings → Devices → Developer mode，随后 Add Device，选择 `MuseGadget-0B7A2C`。按 App/设备提示，在确认提示出现后再按设备按钮确认，并配置可用的 2.4 GHz Wi-Fi。

配对成功后，按住右侧上方按钮说话，松开发送语音留言，默认回复为屏幕文字；此模式不内置回复朗读。右侧下方按钮短按睡眠/唤醒，长按 1.5 秒关机。头像上下拖动调整音量，横向滑动进入设置或查看最近回复。

## 后续编译

遵循 `muse-gadget-sdk/esp32/AGENTS.md`，要求 ESP-IDF v6.0.3。使用独立 build 目录，目标 esp32s3，依次加载：

```text
sdkconfig.defaults
devices/sdkconfig.muse
devices/sdkconfig.muse-waveshare-s3-175c
```

## 实验性实时语音（2026-11-24）

设备已完成手机配对并在线。已基于上述上游提交，使用 ESP-IDF v6.0.3 编译并烧录实验性实时语音固件。

- 本地配置覆盖文件：`config/sdkconfig.realtime-voice`。
- 导出镜像：`firmware/muse-waveshare-s3-175c-realtime/muse-gadget.bin`。
- SHA256：`34772F603C7DFAEBB954D7567B0639CC26CAC450295C01A713EC49B487DF29AA`。
- `CONFIG_MUSE_REALTIME_VOICE=y`，默认 app_id、静默 45 秒挂断、最长 15 分钟；未开启问候语和未校准的软件 AEC。
- 4 MB 应用槽剩余 45%；新旧分区表相同。只写应用和 OTA 初始选择数据，未擦除 NVS。启动后自动重连 Wi-Fi 和 Muse，原 Token、配对、音量等设置保留。
- 实时语音专项 80 项测试通过。完整主机回归两次未完成：首次停留在头像测试的文件复制，容器内部重试停留在头像渲染子进程，均已中止；见 `logs/test-host-native.txt`，不能将中止当作通过。
- 构建日志：`logs/build-realtime-native.txt`；烧录：`logs/flash-realtime.txt`；启动：`logs/boot-realtime.txt`。

操作：屏幕亮起时，**短按右侧上方按钮开始实时通话，再按挂断**。先说话再等待回复；播放时麦克风暂时关闭，轮流说话。长按仍发送语音留言，默认只显示文字回复。旧版 A4 流程图中“长按说话并听语音回复”的表述不适用于默认语音留言模式。

尚待用户实际确认通话接通和完整语音回复；服务器必须支持该设备凭据的实时通话。

## 中文方框修复（2026-11-25）

用户确认：开发板发送的语音已到达手机 Muse App，App 能给出中文回复。因此不能将屏幕方框判断成中文识别失败。

检查已烧录配置发现 `CONFIG_MUSE_CJK_FONT` 未开启。上游 Kconfig 明确说明，关闭此选项时中文显示为方框。本地覆盖配置现已启用 GNU Unifont CJK 字库，保留实验性实时语音。新构建、烧录和屏幕验收需分别核实，不能把字体修复视为语音输出已经修复。

中文修复固件已编译成功并烧录：`firmware/muse-waveshare-s3-175c-realtime-cjk/muse-gadget.bin`，大小 `0x361000`，4 MB 应用槽剩余 16%。SHA256 为 `B7A68C1675AEB6A602EC850352A4DF428DD6A3FD6FA37C42B5B6419BF2DC5380`。导出的 sdkconfig 确认 CJK 字库和实时语音均开启。相关回复显示及实时通话测试共 85 项通过，日志为 `logs/test-cjk-realtime.txt`。

已确认 COM3 的 USB 序列号与原开发板一致；分区表与原版完全相同。本次只更新应用和启动槽选择，未擦除 NVS。烧录校验通过，30 秒启动观察中 UI、音频初始化成功并自动重连 Muse，未见 panic/abort/assert。烧录及启动日志为 `logs/flash-realtime-cjk.txt`、`logs/boot-realtime-cjk.txt`。中文屏幕效果待用户实际确认；语音回复仍需单独验证。

## 语音输出诊断

用户已确认中文字库修复成功，开发板能显示 Muse 回复。COM3 上运行 SDK 内置 MP3 自测，日志显示 22,125 字节、153 帧、生成 58,752 个采样（3.67 秒），见 `logs/playback-test.txt`；实际听感尚待用户确认。

随后通过 SDK 文档中的串口 d/u 键模拟短按，真实发起实时通话。`POST /voice/realtime` 返回 HTTP 404，固件记录 `MUSE DIDN'T TAKE THE CALL`，0 个音频帧播放；`POST /voice/end-call` 得到确认，通话已结束。见 `logs/call-admission-test.txt`。这证明该次实时语音没有获得服务端接受，不能靠补字库或调大音量修复；404 本身不能区分路由缺失、服务版本或权限隐藏。

语音留言模式默认只回文字；若继续使用 Muse 作为 Agent 并实现稳定朗读，需要另行接入 TTS，或等待官方实时语音接口对该设备可用。新的语音服务、凭据及运行位置需由用户选择后再配置。

## 电脑本地中文 TTS 试用版

使用电脑已安装的 Windows 普通话语音和 FFmpeg，完全在本机生成 MP3；没有接入第三方语音云服务。Muse 继续处理问答。固件 `firmware/muse-waveshare-s3-175c-local-tts/` 已构建、校验并烧录，中文字体保留，关闭返回 404 的实验性实时通话。85 项现有回复/语音协议回归测试通过；这不等同于新增 HTTP 工作线程已完成设备验收。

链路：开发板语音留言 → Muse 文字回复 → 局域网电脑 TTS → 开发板 MP3 解码播放。按住上方按钮说话、松开发送。电脑必须开机且服务运行；服务失败时保留屏幕文字。此版基于设备保存的字幕文本合成，单条长回复最多朗读已保存的 1023 UTF-8 字节，超出部分仍可通过 Muse App 查看。服务返回 MP3 限制 384 KB。

- 电脑地址：`192.168.18.90`，端口 `8765`；仅接受本机及开发板 `192.168.18.109` 的请求。地址变化后需要调整服务配置及固件端点。
- 开启后台服务：在项目目录运行 `./scripts/start-local-tts.ps1`。当前会话已经启动；没有设置开机自启。
- 服务端：`scripts/local-tts-server.py`、`scripts/synthesize-local.ps1`。本地 `/health` 与中文 HTTP 合成测试已通过，输出在 `output/local-tts-http-test.mp3`。
- 不保存回复正文；服务日志只记录文本字节数、音频大小与耗时：`logs/local-tts-server.txt`。语音合成期间的临时文本和音频自动删除。
- Windows 防火墙放行规则脚本：`scripts/allow-local-tts-firewall.ps1`，仅针对私人网络、本机 TTS 端口和指定开发板。普通进程添加规则得到“拒绝访问”，没有创建规则；随后真实设备请求已成功，当前不需要额外修改防火墙。仅在未来网络环境变化导致请求被拦时才需要管理员运行该脚本。
- 新增固件异步工作线程：`muse_local_tts.cpp`；配置：`config/sdkconfig.local-tts`。合成和 HTTP 下载不阻塞 Muse 会话，过期请求的结果丢弃。

构建日志 `logs/build-local-tts.txt`，烧录日志 `logs/flash-local-tts.txt`，启动日志 `logs/boot-local-tts.txt`。启动正常且自动重连 Muse。

### 已完成的设备链路测试

`scripts/test-local-tts-roundtrip.py` 用电脑播放固定测试句并通过设备麦克风发送给 Muse。录音音量较低，不能据此断言固定句转写准确，但实际收到 Muse 的 45 字节文字回复，触发本机合成。服务端在 0.47 秒内返回 13,196 字节 MP3，设备记录 `muse_local_tts: HTTP 200`，解码后播放进度到 complete，`muse reply: 4.34s of audio`。松开说话键到开始回复音频约 6 秒。完整日志 `logs/local-tts-roundtrip.txt`。此链路测试通过；最终听感由用户确认。

### 当前音色：瑶瑶

电脑 TTS 现使用 `Microsoft Yaoyao`，后台已重载并通过 HTTP 合成试听验证，无需重新烧录 ESP32。试听：`output/yaoyao-preview.mp3`。本机语音及 PowerShell 运行时设置保存在 `config/tts-voice.json`；旧版 Windows PowerShell 无法枚举该音色，因此配置指向已验证可用的 PowerShell 7。若 Codex 运行时目录升级后原路径失效，需要更新该路径。要切回慧慧，将 voice 改为 `Microsoft Huihui Desktop`，配置会在下一次合成时读取。

### 樱桃丸子云端接入（2026-11-26）

云端接入代码已部署到同一个局域网 TTS 网关，兼容豆包语音新版 API Key 和旧版 AppID + Access Token。使用官方 V3 SSE 接口，樱桃丸子 1.0/2.0 分别绑定 `seed-tts-1.0`/`seed-tts-2.0`，避免混用音色和模型。音频限长、完成帧、错误与加密凭据测试共 10 项通过；尚未填写真实凭据，因此未进行收费调用，也不能宣称真实云音色已验证。

设备侧 HTTP 等待时间从 5 秒增到 30 秒，以适配云合成；兼容固件位于 `firmware/muse-waveshare-s3-175c-cloud-tts-ready/`，已构建并烧录，保留 NVS。凭据未配置时，服务继续使用本机瑶瑶。云端正式启用后，回复文字会发送给火山引擎合成；失败默认回退本机语音，日志记录回退原因。

运行 `scripts/configure-cloud-tts.ps1`，在本机遮蔽窗口粘贴密钥。点击验证会调用一次云合成；只有成功后才使用 Windows DPAPI 加密保存凭据，并把 provider 切为 volcengine。密钥不写入 ESP32、普通配置、聊天或日志。生成的真实 API 试听为 `output/yingtaowanzi-api-test.mp3`。开通说明见 `output/樱桃丸子开通说明.md`。

### BytePlus Daisy（海外服务）

用户已注册 BytePlus、获取 API Key，并在控制台试听确认喜欢 Daisy。后台现已支持 BytePlus 新加坡端点 `https://voice.ap-southeast-1.bytepluses.com/api/v3/tts/unidirectional`；Daisy 使用 `seed-tts-2.0` 与 `zh_female_yuanqi_uranus_bigtts`。海外接口的流式 JSON 与国内 SSE 分开解析，15 项离线测试通过。凭据带服务标记，防止海外密钥误发国内服务。

本机配置窗口默认选择 `BytePlus Daisy · TTS 2.0`，通过一次真实合成验证后才保存凭据和启用 BytePlus。配置里的 provider/cloud_service 会设为 byteplus，试听输出为 `output/daisy-api-test.mp3`。后台服务已重载，不需要重新烧录设备。当前最终是否成功以 `logs/cloud-tts-setup-result.json` 与实际设备播放为准；未填入凭据前仍用本机瑶瑶。

### MiniMax 接入（当前方案，2026-11-26）

用户的 BytePlus TTS 2.0 激活被企业认证要求阻止，已转向 MiniMax。电脑网关已部署 MiniMax 海外同步 TTS：`https://api.minimax.io/v1/t2a_v2`。默认 Speech 2.8 HD、普通话 Cute Spirit（窗口显示“可爱精灵”），另提供 Soft Girl（柔软少女）、Sweet Lady（甜美女声）。模型和音色来自官方接口及系统音色列表，不使用 BytePlus 音色编码。

- 打开 `scripts/configure-cloud-tts.ps1`：当前默认 MiniMax 可爱精灵。只填写 MiniMax 标准 API Key，不填写 BytePlus Key，也不使用仅支持编程模型的订阅专用 Key。获取地址 `https://platform.minimax.io/console/keys`。
- 点击验证将调用一次语音合成，使用账号试用额度或计费余额。成功后才加密保存凭据并切换 provider/cloud_service 为 minimax；失败保留原有配置。
- 请求正文的回复文字会通过 HTTPS 发送到 MiniMax。鉴权是 Bearer API Key，密钥只存电脑 DPAPI 加密文件，不写入固件或日志。凭据服务标记会阻止跨厂商误发。
- 成功后真实试听输出为 `output/minimax-api-test.mp3`，后台下一次请求自动使用新配置。云端失败默认回退本机瑶瑶。
- MiniMax 和既有云端客户端的离线测试共 21 项通过。未填写有效 MiniMax Key 前不能宣称真实 API 已验证。当前本地 TTS 自测通过，无需更改设备固件。

官方资料：`https://platform.minimax.io/docs/api-reference/speech-t2a-http`、`https://platform.minimax.io/docs/faq/system-voice-id`。

### 日语温柔少女朗读（2026-11-26）

当前默认音色为 MiniMax `Japanese_GracefulMaiden`，`config/tts-voice.json` 中 `translate_to=Japanese`。Muse 原始中文回复仍直接显示在开发板；电脑中转仅将朗读副本通过 MiniMax-M3.1-Flash 翻译成日文，再调用 Speech 2.8 HD。翻译和语音均使用已配置的 MiniMax API 账户计费。失败时沿用本地中文语音回退。无需重新烧录，电脑中转服务须保持运行。

中文可爱精灵配置备份：`config/tts-voice.chinese-cute-spirit.json`。翻译与语音端到端短句测试成功，约 10 秒；长回复可能超过开发板 30 秒请求超时。测试覆盖拒绝截断、推理内容、无效响应以及脱敏错误。

日语模式故障修正：一次云端 ValueError 曾触发 Windows 中文回退；现已设置 `fallback_local=false`，云端失败时保留文字、不使用本地中文朗读。增加 credentials / translation / speech / audio_conversion 分阶段脱敏日志。旧日志不足以确定 ValueError 根因；较长回复翻译及合成复测成功。

### 日历页固件（2026-11-26，待接 USB 烧录验证）

新增 `CONFIG_MUSE_CALENDAR`：从角色页左滑到设置页，再左滑进入 Google Calendar 页。进入时或点击 Refresh，通过开发板自己的 Muse 加密会话查询未来七天最多八条日程，不经过电脑语音中转，不新增 Google OAuth 凭据。以 Muse 返回的中文纯文本摘要显示，日程本身的时区由 Muse 查询结果注明；这不是 Google Calendar 原始 API 数据或 Google Tasks 列表。

完整回复后更新并保存一份最长 4095 UTF-8 字节摘要到设备 NVS，断网或刷新失败时保留旧数据并显示状态。仅查看和手动刷新，无后台主动通知、自动定时提醒、勾选完成或直接编辑功能。每次刷新会向 Muse 发送一条只读日历查询，短时间重复点击限流，正在录音或处理聊天时不抢占当前任务。

固件：`firmware/muse-waveshare-s3-175c-calendar/muse-gadget.bin`，SHA256 `332d8fda215a9f8233e1cd4c177eb94805b6ba1acc1ac15e7221483dd9dd0f25`，大小 0x351000，4 MiB 槽位仍剩 17%。构建成功；会话 43、中文回复布局 5、按住说话 UI 74、回复进度 1，共 123 项相关主机测试通过。未运行完整无关主机套件。当前未检测到串口，尚未烧录，未做真机滑动/日历查询验证；后续只写 app 和 otadata，保留 NVS 配对及 Wi-Fi。

日历固件已烧录：COM3，ESP32-S3 rev0.2，MAC c4:9e:7e:0b:7a:2c；写入 0x1d000 otadata 与 0x20000 app，校验通过。启动确认 Waveshare 1.75C、466x466 UI 正常、Wi-Fi 获得地址并成功连接 Muse VM，18 秒观察未见 panic 或重启循环。启动日志：`logs/calendar-firmware-boot.txt`。日历页触控及实际日程查询仍待用户在屏幕操作验证。

### 日历圆角卡片界面（2026-11-26）

日历页改为每条日程一个 318×76 圆角泡泡：深蓝/青色底、细边框、左侧强调条；标题固定单行，超出宽度显示省略号，日期时间独立一行，同样截断。最多八条，纵向滚动；保留横滑返回设置页。查询提示改为 JSON 的 timezone/events/when/title/message 格式，旧段落缓存需要刷新后转换为卡片。空列表、无效格式均不伪造事件；解析器限制条目数、清理换行并按完整 UTF-8 截断长标题。

新固件 `firmware/muse-waveshare-s3-175c-calendar-cards/muse-gadget.bin` 已构建并在 COM3 烧录校验通过，保留 NVS 和 Wi-Fi；SHA256 `125952daca0f117d87fbe6dcc80842ae15d6424fc7d377d21ad6fed5f10b079b`。新增真实解析器主机测试通过，会话 43 项测试通过。屏幕实际卡片外观及真实日程数据仍待用户操作查看。

日历页面位置调整：现在从左到右为「日历 / 文字回复 / 角色 / 设置」。从角色页右滑一次进入文字回复，再右滑一次进入日历；圆角卡片样式不变。设置页为最右边。已更新两端可滑方向、底部分页圆点索引；界面 74 项与中文布局 5 项测试通过，固件构建通过。固件输出 `firmware/muse-waveshare-s3-175c-calendar-left/muse-gadget.bin`。

### 主页角色动画停滞修复（2026-11-26）

原因：日历移到文字回复左侧后，角色页实际位于第 2 列，但 frame_tick 仍硬编码第 1 列偏移 `s_w` 来判断角色是否在屏幕内，导致在主页也提前 return。改为比较 tileview 滚动位置与 `lv_obj_get_x(s_face)`，与现有音量手势判断一致。新增真实 frame_tick 回归覆盖第 0/1/2 列：停稳时渲染、滑动中与其他页暂停、返回后恢复。74 项触摸/帧循环测试通过，固件构建通过。修复固件：`firmware/muse-waveshare-s3-175c-avatar-fix/muse-gadget.bin`。

### 日历页视觉统一（2026-11-26）

沿用设置页配色（正文 f2efff、次级文字 8b84a8、卡片 1a1530、边框 2e2552、强调 a77dff），移除交替蓝绿卡片。标题对齐文字回复页 y=55；刷新按钮对齐其 190×42、21px 圆角和 y=372，加入刷新图标及按下/刷新中状态。所有颜色接入 muse_theme_lvgl 主题接口，与其它页面同步。卡片保留单行标题省略和独立时间；只在内容改变时重建列表，状态变化不会重置滚动位置。日程解析及主题设置测试通过，构建通过。固件：`firmware/muse-waveshare-s3-175c-calendar-theme/muse-gadget.bin`。

### 日历首页与圆屏滚动动效（2026-11-26）

页面顺序改为「文字回复 / 日历 / 角色 / 设置」：主页右滑一次是日历，再右滑一次是 Reply。同步修改可滑方向和分页圆点，保留动画按角色页实际位置判断的修复。

日历卡片最大宽度增至 350px，按卡片中心到圆屏中心的距离，以二次曲线连续缩小横向比例（256 到 168），纵向轻微压缩（256 到 227）；以卡片中心为轴。监听 LV_EVENT_SCROLL，无独立动画对象、不反复重建文字和卡片，固定布局避免滚动范围随缩放跳变。标题继续单行省略，紫色主题不变。74 项帧/触控测试和日程解析测试通过，固件构建通过。固件：`firmware/muse-waveshare-s3-175c-calendar-curve/muse-gadget.bin`。动效实际流畅度需在日历页上下滚动体验。

### 日历自动刷新（2026-11-26）

移除手动刷新按钮，将日程滚动区域增高到 292px。进入日历页自动查询（30 秒防重复进入），页面可见时每 5 分钟刷新；失败后每 1 分钟重试，后台页面不轮询、请求未完成不重复提交，聊天忙碌时不抢占。自动调度边界已加入真实解析器主机测试并通过。

顶部保留简短状态文字，移除中点、特殊省略号和原始时间状态，初始化为空以避免默认标签闪现；无功能切换按钮。可能的乱码原因尚未通过截图确认，后续需用户目视验证。保留圆屏卡片缩放和当前页面顺序。固件构建通过，输出 `firmware/muse-waveshare-s3-175c-calendar-auto/muse-gadget.bin`。

### 今日事项与滚动性能优化（2026-11-26）

仅查询日历所在时区今天的事项，最多六条。JSON 增加 day 和每条 date，解析时只接受 date==day 的条目；测试覆盖混入明天事项的过滤与六条上限。使用独立 today_agenda 缓存键，不再显示旧七天摘要。自动刷新、无按钮及 Reply/日历页面顺序不变。

移除卡片子树横纵 transform 缩放，改为不透明卡片宽度和中心位置随滚动改变，文字按当前宽度单行省略。只更新视口内卡片、宽度按 4px 合并、滚动更新限至约 30 次/秒，停止时补齐最终状态；卡片重建时屏蔽滚动回调。减少离屏绘制与缩放层开销，未测得真实 FPS，效果需真机体验。

解析/自动刷新测试与 43 项会话测试通过，固件构建通过。固件：`firmware/muse-waveshare-s3-175c-calendar-fast-today/muse-gadget.bin`。

### 15 分钟刷新与低开销视觉微调（2026-11-26）

日历页可见时按上次请求时间每 15 分钟刷新，返回页面、失败均不提前重试；首次无请求记录时加载。若启动时有可信且仍在15分钟内的缓存时间，则复用剩余间隔。测试覆盖900秒边界、页面切换不提前请求、失败不加速和重复请求屏蔽。

保持现有对象数及轻量宽度效果，去掉卡片边框绘制，强调条由5/3像素系收细为3px×28px，微调正文与时间垂直间距、首项时间色彩；统一紫色层次，无新增动画/渐变/阴影/绘制对象。固件构建和日历测试通过，输出 `firmware/muse-waveshare-s3-175c-calendar-15min/muse-gadget.bin`。

### 轻量 Muse 草地主页（2026-11-27，待 USB 烧录）

用户决定不接入外部宝可梦库，改用原有 Muse 和程序绘制的像素草地。新增 MUSE_GARDEN（1.75C 默认开启），在现有 64×64 索引色渲染器中缓存一块圆形草地、池塘、小花和步道，将原 Muse 下采样为半尺寸置入场景；闲置时缓慢移动，原有监听/思考/说话和开心表情保留，轻点沿用 make_happy，开心时轻跳，装饰小蝴蝶摆动。没有外部素材、网络请求或新图像解码任务。使用原局部脏矩形刷新路径，新增静态缓冲按现有 linker.lf 放入 PSRAM。

真实渲染预览：`output/muse-garden-preview.png`；没有修改配对、语音、日历或页面导航。固件大小仍 0x351000，槽位剩17%。ASan/UBSan 场景渲染全状态测试、说话动画3项、触控/帧循环74项均通过。固件：`firmware/muse-waveshare-s3-175c-garden/muse-gadget.bin`。当前未检测到串口，尚未烧录或真机验证。

草地主页已于 2026-11-27 在 COM3 烧录，芯片/MAC 与原开发板一致，应用与 otadata 校验通过，NVS 配对及 Wi-Fi 保留。启动日志确认 466×466 UI、Wi-Fi 及 Muse VM 连接正常，14 秒观察未见 panic/重启循环；日志 `logs/garden-boot.txt`。实际动画与触摸效果待用户目视体验。

### 全屏草地主页（2026-11-27）

MUSE_GARDEN 开启时，画布由320扩大为466×466，中心固定(0,0)，回复期间不再随原角色缩放布局收小。草地源图填满64×64网格，由物理圆屏裁切，移除内部圆形岛屿黑边；进度环底轨透明，进度提示保留。角色合成尺寸由32降至22网格像素，抵消画布放大，保持接近上一版的角色物理大小；场景与角色动画、轻点开心交互不变。

细化弯曲小路与脚下影子，背景地形去掉深色网格描边，角色仍保留像素纹理。全屏真实渲染预览 `output/muse-garden-full-preview.png`。466像素全幅边缘、所有语音状态的ASan/UBSan渲染测试通过；中文回复布局5项测试通过，固件构建通过。固件：`firmware/muse-waveshare-s3-175c-garden-full/muse-gadget.bin`。

### 主页圆形图标底（2026-11-27）

草地主页右上语音和右下锁屏图标增加与左上喇叭一致的64px深色圆底（COLOR_METER_OFF），在原对象上设置背景/圆角与内边距，不新增对象或动画。语音图形居中保留原触摸回调、显示隐藏机制，锁屏图标文字居中，保留原交互。固件构建通过，输出 `firmware/muse-waveshare-s3-175c-garden-controls/muse-gadget.bin`。

### 三个主页按钮等边距（2026-11-27）

圆圈仍为64px，中心统一为相对屏幕中心的(-143,-120)、(+143,-120)、(+143,+120)，右侧上下随原板载方向映射保留。三者半径 sqrt(143²+120²) 相同，因此距466圆屏边缘约14.3px；喇叭长按时原有放大动画仍保留。仅位置调整，不改变功能或增加对象，固件构建通过。输出 `firmware/muse-waveshare-s3-175c-garden-spacing/muse-gadget.bin`。

### 草地与角色细节升级（2026-11-27）

屏幕物理分辨率保持466×466。草地场景的实际索引色画布从64×64提升到128×128，角色合成从22×22提升到44×44，物理显示大小基本不变，恢复更多原64像素角色的脸部和轮廓细节。对应局部刷新检测网格也从64提升到128，避免细小变化漏刷；新增缓冲沿用PSRAM映射。草地、路径、花朵、池塘更鲜明，角色去掉深色像素网格线，池塘增加岸边/高光，纹理以确定性hash分布防止斜线重复。

背景仍只生成一次，动画沿用局部脏矩形刷新。更高细节会增加缓冲和检测工作量，未宣称零额外开销或测得FPS。ASan/UBSan全状态渲染测试和74项触摸/帧测试通过，固件构建通过。真实渲染预览 `output/muse-garden-hd-preview.png`，固件 `firmware/muse-waveshare-s3-175c-garden-hd/muse-gadget.bin`。

### 主页三种互动与独立音量面板（2026-11-27）

主页轻点沿用开心/爱心反应，上滑触发连续跳跃，下滑触发左右摇摆；横滑仍是翻页，主页纵向手势不再改变音量。复用原纵向方向判定与触摸占用锁，滑动后不会额外触发轻点；监听/回复时不接收闲置互动。新可选 muse_pixel_interact API 由内置草地实现、UI 提供弱空实现以兼容旧自定义角色。

点击左上喇叭打开其下方的音量滑条面板；滑动实时预览，松手或关闭才保存改变的音量，点击外部透明遮罩关闭且吞掉该次点击，不触发底层角色/按钮。面板打开时禁止主页翻页与触摸说话；静止长按滑条静音，恢复并保留长按前已保存的音量，显示 MUTE，后续拖动到正值可恢复声音。旧喇叭长按切换入口在草地模式关闭。

真实UI函数主机测试覆盖打开/外点关闭、内部点击不关闭、预览不反复写入、松手保存、长按静音不丢音量、拖动长按不误静音、三种动作以及横滑不改音量；ASan/UBSan角色全模式渲染测试与74项按住说话/帧回归通过，固件构建通过。固件 `firmware/muse-waveshare-s3-175c-garden-interactions/muse-gadget.bin`。实际触屏手感待真机体验。

### 森林小镇环境与低开销循环动画（2026-11-27）

使用内置 image_gen，以用户森林小镇参考图生成新正方形背景，素材保存 `assets/muse-environment/forest-town-source.png`，原始提示词 `assets/muse-environment/generation-prompt.txt`。中心留给现有 Muse，周围红屋顶小屋、树林、樱花、池塘瀑布和小路；图中不含按钮、文字或角色。

离线 `scripts/build-garden-environment.py` 将128×128素材量化为64色，生成 `esp32/avatar/muse_garden_environment.h`。水流预制4帧（约5fps），花草5个小块各预制4相位（0/右/0/左，约2fps并错开相位）；无变化的第6块已剔除。所有图像和小块循环帧存Flash，运行时只是有界索引复制，无流体/风场模拟、图片解码、实时生成或额外任务。保留128格脏矩形刷新、Muse三种互动、音量弹窗、日历及Reply导航。

主机ASan/UBSan实际渲染测试验证水流有变化且0.8秒闭环、花草有变化、所有角色模式；真实UI控制测试通过，固件构建通过，大小0x361000，4MiB槽位余16%。预览 `output/muse-forest-loop-preview.png`。固件 `firmware/muse-waveshare-s3-175c-forest-loops/muse-gadget.bin`。

### 翻页像素渐隐（2026-11-27）

只在主页横向离开/返回时启用：根据与角色页的滚动距离选择0..16过渡级别，左右边缘约20个场景像素的衰减更强，使用4×4有序像素抖动淡入邻页背景颜色。主页停稳时关闭渐隐，保留原满屏鲜明颜色，不引入永久黑圈。角色和场景一起渐淡，导航/控件不变。

像素色阶表和横向抖动表在过渡级别改变时预计算，正常帧保留原快速路径；不用全屏透明图层、不增加动画任务。淡化后的采样继续走原显示解码/脏矩形路径。新增可选muse_pixel_transition接口，UI弱空实现兼容旧角色。实际渲染测试覆盖边缘先淡、完全消失、恢复时逐像素一致；角色/交互测试与74项触控回归通过，固件构建通过。输出 `firmware/muse-waveshare-s3-175c-forest-fade/muse-gadget.bin`。

### 撤销翻页渐隐（2026-11-28）

用户反馈翻页渐隐容易卡死，按要求彻底移除其UI滚动回调、过渡接口、色阶/抖动缓存和采样分支，恢复渐隐前的普通翻页绘制。保留森林小镇、水流/风吹循环、128像素场景、三种动作、音量滑条、日历及Reply导航。并未仅将效果设为透明度0，后续源码构建也不会带回渐隐逻辑。

渲染与实际UI交互主机测试通过，固件构建通过。回退固件：`firmware/muse-waveshare-s3-175c-forest-no-fade/muse-gadget.bin`。没有断言已定位卡死的底层根因，需真机翻页体验确认。

### 右侧半透明控件与水平音量（2026-11-28）

在彻底撤销渐隐的版本上合入新布局：喇叭由左上移到右侧正中，中心(+187,0)，位于麦克风与锁屏之间；与另两个64px圆圈的径向边距保持约14px（整数坐标误差<1px）。三个背景使用LV_OPA_60，仅背景半透明，图标仍不透明。音量弹窗改为居中的280×94面板和240×16水平滑条；实时预览、松手保存、外点关闭及长按静音逻辑保留。

渐隐残留搜索为空，实际渲染与UI控制主机测试通过，固件构建通过。输出 `firmware/muse-waveshare-s3-175c-controls-horizontal/muse-gadget.bin`，保留森林、水流/风吹、角色互动、日历与Reply导航。
