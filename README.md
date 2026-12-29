# Minecraft AI Companion Bridge

**26.4.1 实验分支**　[Windows 新实例安装、构建与验收说明](port/README.md)。此分支包含 LGPL 模组移植补丁。下文 1.21.11 内容仅对应原版桥接器。

给个人 Minecraft Java 单人世界用的本地决策接口。Windows 上运行 [AI Companion](https://github.com/adevivo/ai-companion)，Mac 通过官方 CLI 为每个伙伴选择一次高层行动。实体、采集、战斗和寻路仍由模组的 PlayerEngine 处理。

**0.1.0 · 接口预览版**　合成模组已分别打通真实 GPT-6.3 Astra 和 Cage 内 Claude Sonnet 5.5。Windows 游戏实机、双伙伴协作和跨存档恢复尚待验收。代码和自检包不包含游戏、模组、模型、账号或订阅。

## Windows 快速开始

1. 下载并完整解压发布包。需要 Python 3.12，命令行能运行 `python`。双击 **`windows\test.cmd`**，出现 `Sample config, HTTP protocol and foreground cleanup passed.` 即通过。此步骤只在临时目录写入样例，服务会退出。
2. 要保持模拟接口运行，双击 **`windows\mock.cmd`**。用 `windows\check.cmd` 确认模式。模拟回复始终含 `MOCK`，动作留空。按 Enter 停止。
3. 要接游戏，使用独立的 **1.21.11 Fabric 单人实例**、AI Companion 0.4.4 和相应依赖。退出游戏后用 `windows\configure.cmd` 新建配置，已有配置会保留。详见 [Windows 操作和故障排查](windows/README.md) 与 [上游版本、下载及协议](UPSTREAM.md)。

## Mac 真实后端

只在可信的个人机器上运行。用现有官方登录，不向程序提供密钥。真实请求会把消息、状态与上下文发送给所选模型服务，消耗订阅额度。请确认自己的订阅条款、工作区和超额付费设置适用。程序不购买额度，不切换账号，不提供公网服务。不要在公司工作区或多人不可信主机上运行。

- Mac 需要 Python 3.9+，PATH 内的官方 `codex`。实测 0.180.0，使用 [Codex app-server](https://developers.openai.com/codex/app-server/) 的 stdio 实验协议。可运行 `codex app-server generate-json-schema --experimental --out <空目录>` 查看本机 `ThreadStartParams` 等定义。缺少隔离回执或无法确认个人普通用量时拒绝请求。
- 可选 Sonnet 需要已配置好的 Cage、现有个人 Pro/Max 登录、可调用的 [Claude Code](https://code.claude.com/docs/en/cli-reference) 和本机 `local-claude` 调度器。实测 CLI 2.1.358。调度器是宿主环境的私有依赖，仓库不含其实现。对接约定见 [Cage 适配器](cage_backend.py)。仅使用已登记的配置，在 Mac 终端设置 `export MC_CAGE_PROFILE='已有配置名'`。没有此环境可单用 Astra。
- 先运行 `python3 smoke.py mock`。明确要消耗订阅时，另运行 `python3 smoke.py astra` 或 `python3 smoke.py both`。后者用两个虚拟实体先后请求两个真实模型。自检占用 31415，勿和常驻窗口同时启动。

### 绑定与启动

Windows 和 Mac 须已有可信且验证过主机密钥的 SSH 连接。Windows 的 `connect.cmd` 仅做本地端口转发。没有该通道时可独立跑 Windows 模拟模式。不要将端口改成全网监听。

1. 在 Mac 仓库运行 `python3 bridge.py --discover`。Windows 结束模拟窗口，运行 `connect.cmd`。在私人存档里只召唤 Astra 并发言，核对 Mac 终端打印的实体标识。发现模式只返回 MOCK。结束隧道，Mac 端 Ctrl+C。
2. 用观察到的标识替换下方 UUID。每个存档选择不同的本地标签。保持同一标签，单次只开一个世界。

```sh
python3 bridge.py --world forest --bind astra UUID
python3 bridge.py --world forest --live --minutes 30
```

3. Windows 重新运行 `connect.cmd`，确认显示 `live` 后进入原世界。用 `@Astra: 请采集 4 个原木` 开始验收。通过模型回执、实际首次动作、物品栏和任务反馈分别计时。
4. 需要第二个伙伴时，停桥后再用发现模式，确定唯一新增的 Sonnet 标识，运行 `python3 bridge.py --world forest --bind sonnet UUID`。按上文配置 Cage，再启动同一世界的 `--live`。两个伙伴共用一个本地端口，默认不互聊。Cage 会在服务启动时预热，并持有调度锁直到退出。适合短时测试，用完请 Ctrl+C。调度器会保留原本已在运行的环境。
5. 每个世界的 `.local/<标签>.json` 可在停桥时编辑 `persona` 和 `goal`。换绑会保留该后端的人格和目标，旧 UUID 失效。重生或切换世界后须重新核实。没有自动识别世界的 HTTP 字段。复制存档可能复用 UUID，必须更换标签。

## 协议和限制

- 仅监听 `127.0.0.1:31415`。支持 `GET /health` 和 `POST /v1/chat/completions`。请求的 `model` 固定为 `companion`，仅接受上游主回合的 `json_object` 或固定的 `reply` schema。只返回单条非流式结果。温度和令牌参数仅检查类型与范围，CLI 不保证按这些值采样。辅助文本、建筑 DSL、向量和语音均未实现。
- `x-grok-conv-id` 只用于在本地已绑定的 UUID 中查找后端。它不证明调用方身份。信任边界是两台个人设备、设备上的本地进程与现有 SSH 通道。未知 UUID 返回 403，禁止按发言内容切换模型。只从本地终端绑定。HTTP 拒绝带 Origin 或 Authorization 的请求。
- 整体请求体最多 160000 字节，2–96 条消息，总计 32000 字符。命令仅允许空、idle、stop、eat、部分 bodylang、get、follow、scan、equip，见 [校验器](protocol.py)。桥不执行动作。物品 ID 和实际可行性仍由模组判断。
- 整个进程一次一个真实请求。冲突直接返回 429。每次启动持续 1–120 分钟，默认 30。全局最短间隔 2 秒，20 秒重复拦截，滚动每分钟 6 次、每 24 小时 40 次。发起前记账，失败也计数，重启不重置。桥不重试。70 秒超时返回 504，断连和停服会取消本地 CLI。远端是否已消耗用量无法由进程退出证明。模组有自己的 90 秒超时与 20 次上限。
- Codex 强制 ChatGPT 登录、普通速度、空动态工具和环境列表、临时线程，验证隔离策略后才提交游戏数据。Claude 使用 Cage 专用临时空目录、无工具、严格 MCP、禁用命令和会话持久化，校验初始化及结果。两方都不沿用上一回合 CLI 会话。Codex 普通用量未知或任一已报告窗口达到 80% 时拒绝；Cage 需要两个窗口的有效缓存，超过 2 小时或任一达 80% 时拒绝。缓存过期时先停桥，按本机调度器刷新。
- 会话历史默认随模组请求传递。示例关闭上游跨存档历史写入。可给 `--live` 加 `--remember` 在本机按世界、后端和实体保存最近三句伙伴回复，用于延续对话。不会自动恢复动作。默认仅保存本机绑定与预算摘要。不要分享 `.local/`、游戏日志或真实配置。此项目不含训练或数据集流程。

## 测试与来源

```sh
python3 -m unittest discover -s tests -v
python3 windows/smoke.py
```

CI 在 Windows 和 Ubuntu 检查协议、样例、启动脚本和清理。CI 不调用订阅、不启动游戏。见[验证记录](VALIDATION.md)。独立桥接代码使用 [MIT](LICENSE)。上游模组由 NeoVetta 开发，保留其 LGPL-3.0-or-later 许可和署名。阅读 [mc-agent](https://github.com/carterwu1120/mc-agent) 和 [codex-vs-claude-minecraft](https://github.com/RodionZyablick/codex-vs-claude-minecraft) 的 CLI 调用思路，两者未见明确开源许可，未复制代码。
