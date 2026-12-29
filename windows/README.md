# Windows 单人测试

下载仓库 ZIP 并完整解压到本地。安装 Python 3.12，确认新终端里 `python --version` 显示 3.12。启动脚本使用标准库，无需 pip、管理员权限或模型密钥。

## 先在 Windows 上跑通协议

双击 `mock.cmd`，看到 `Ready (mock)` 后保持窗口打开。双击 `check.cmd` 可查看当前模式。浏览器也能访问 [健康检查](http://127.0.0.1:31415/health)。回到启动窗口按 Enter 即可停止。

双击 `test.cmd` 可自动自检。要从终端测试配置写入、拒绝覆盖、真实 HTTP 请求与进程退出，在空闲端口 31415 下从仓库根目录运行 `python windows\smoke.py`。这个检查使用固定回复，不连接模型或启动游戏。

## 接入个人游戏实例

1. 在独立游戏目录安装 Minecraft Java 1.21.11、Java 21、Fabric Loader ≥ 0.17.2。将对应版本的 Fabric API、Architectury API ≥ 19.0.1 和 [AI Companion 0.4.4+mc1.21.11](https://github.com/adevivo/ai-companion/releases/tag/v0.4.4%2Bmc1.21.11) 的运行版 JAR 放进 `mods`。版本依据见 [上游说明](../UPSTREAM.md)。
2. 关闭游戏，双击 `configure.cmd`，粘贴包含 `mods` 的实例目录绝对路径。脚本只创建 `config\aicompanion.json`。如果已存在，请先备份再手动合并[样例](../examples/aicompanion.json)，尤其需要 `llm.clientBrain=false`、`llm.useGrammar=true`、`llm.endpoint=http://127.0.0.1:31415` 和 `llm.model=companion`。端点末尾不要附加 `/v1`。游戏进程不要设置外部 API 密钥或覆盖模组的 localMode 选项。
3. 保持 `mock.cmd` 运行。用 Fabric 启动新建的单人测试世界，输入 `/companion spawn Astra`，靠近伙伴发送普通聊天 `@你好`，等候包含 `MOCK` 的回复。这一步只验证游戏和本地兼容接口之间的通信。
4. 退出测试世界。启动真实后端前先结束 mock。样例同时列出 Sonnet，在发现模式中再单独核对它的标识。名字和聊天文字只用于游戏内交互。

## 连接 Mac 的真实模型

Windows 需要已有可免交互连接、主机密钥已验证的可信 OpenSSH 别名，以及 Windows 系统的 OpenSSH 客户端。使用专供这条连接的别名，避免别名自带其他转发或启动命令。

1. 在 Mac 仓库目录按[桥接说明](../README.md)启动 `python3 bridge.py --discover`。Windows 双击 `connect.cmd`，输入已有别名，看到 `Ready (discover)` 后保持窗口打开。只让 Astra 在场并触发一次回复。Mac 控制台显示本地伙伴标识，此阶段仍只返回 MOCK。每次只核对一个伙伴。
2. 退出世界，按 Enter 停止 Windows 隧道，在 Mac 端按 Ctrl+C 停止发现服务。Mac 端运行 `python3 bridge.py --bind astra UUID`，将 UUID 替换成刚才核实的标识，然后运行 `python3 bridge.py --live`。有多个世界时，绑定和启动都加同一个该世界专用的 `--world` 标签，避免混用默认映射。
3. 再次双击 `connect.cmd`，看到 `Ready (live)` 后进入同一测试世界。发送 `@你好`，记录真实模型回复、首个动作与任务耗时。重启或重新召唤后如果出现 `unbound`，先回到发现模式核对标识。

需要第二位伙伴时，重新进入发现模式。先核对已知的 Astra 标识，再执行 `/companion spawn Sonnet` 和 `@Sonnet: 你好`。只绑定唯一新增且已核实的 UUID。不要移除再生成 Astra。出现多个不明标识时停止绑定。Mac 侧详见[双伙伴配置](../README.md)。

脚本通过 SSH 把 Windows 本机 `127.0.0.1:31415` 转发到 Mac 本机同一地址和端口。它要求已知主机，禁用代理转发和交互式登录，遇到未知主机、指纹变化或端口冲突时退出。没有现成可信通道时可先用本地 mock。

双击 `check.cmd` 可复查接口模式。健康检查只证明 HTTP 服务可达。回到启动窗口按 Enter 关闭隧道，Mac 服务需在 Mac 端单独停止。桥接服务默认运行 30 分钟，到期需重新启动。

## 排查

- `Config already exists` 表示原配置已保留。更改前先退出游戏，检查启动器为该版本指定的实际目录。
- `Startup failed` 或模式不符时检查另一个启动窗口、31415 端口及 Mac 端进程。窗口仍留着时也可以用 `check.cmd` 复核 SSH 是否已断开。
- 无响应时检查游戏配置、`@` 前缀和聊天距离。样例关闭互聊、语音、向量检索与长期记忆，限制每次会话 20 个模型请求，两次思考至少间隔 5 秒。召唤或自主行为也可能触发请求。
