# Minecraft Java 26.4.1 · AI Companion 实验移植版

仅供个人 Windows 新建单人世界测试。未经 Windows 游戏实机验证。不要升级或载入旧存档，不要把 1.21.11 的模组和依赖混装。保留原版实例。无需在 Mac 启动游戏或服务器。

## Windows 快速开始

1. 在 HMCL 新建独立实例，选择 **Minecraft Java 26.4.1、Fabric Loader 0.20.1、Java 25**，使用独立游戏目录。不要重复安装 Fabric API。找到该实例的游戏目录，确保游戏已关闭。
2. 完整解压测试包。用 Python 3.12 运行，推荐双击包根目录的 `install.cmd`，粘贴上一步的游戏目录（包含 mods 的目录，不选 mods 本身）。脚本核对摘要，只新建三个 JAR 和一份配置，已有模组、配置或存档会阻止安装。也可检查 `instance` 内容后将其中的 mods 和 config 复制到空实例。不要再执行 configure.cmd。
3. 双击 `windows/test.cmd` 自检，通过后双击 `windows/mock.cmd`，保持窗口打开。启动 Fabric 实例，新建临时生存世界，输入 `/companion spawn Astra`，在旁边发送 `@Astra: 你好`。应收到含 MOCK 的回复。模拟模式不会砍树。只在私有本机测试，不对局域网开放。
4. 真实后端仍在 Mac。结束本地模拟，再按仓库根目录 README 的“绑定与启动”操作。前提是两台个人机器已有可信 SSH 连接，Windows 运行 `windows/connect.cmd`，模组地址始终是 `http://127.0.0.1:31415`。先发现、核对并绑定实际实体 UUID，先只测 Astra，再加 Sonnet。没有现成通道时停在本地模拟。不要开放端口或关闭安全防护。
5. 真实验收时观察 `@Astra: 请采集 4 个原木并告诉我结果` 的首动作、物品数量和反馈用时。再测请求超时、退出重进、死亡重生和切换世界，逐次核对 UUID 与任务。模拟响应、离线测试和 CI 均不能证明这些结果。

旧的离线伙伴文件不会自动导入。下线暂存改为存档内目录。保持样例中的 clientBrain、persistHistory、互聊、语音及记忆关闭。HTTP 只传实体标识，复制世界可能复用 UUID，必须按世界单独绑定，不能同时开两个存档。尚未验证第三方模组兼容性。失败时退出实例，保留日志供本机排查，分享前删去姓名、路径、账号、地址与聊天内容。移除独立测试实例即可回退。

## 来源与复现

[NeoVetta 上游 0.4.4](https://github.com/adevivo/ai-companion/tree/7669e79e39e7e05307b48ffb55cd10fa1b01332f) 的非官方移植。保留 PlayerEngine、AltoClef 任务和 Baritone 寻路。补丁与移植工具按 LGPL-3.0-or-later 提供，见本目录 LICENSE、LICENSE.GPL-3.0.txt 和 NOTICE。独立桥接器继续使用根目录许可证。Fabric API 0.170.1+26.4.1 和 Architectury Fabric 23.3.6 为独立依赖，许可证在各自 JAR 内。编译时另用 Cloth Config 和 Mod Menu，安装包不需要它们。内嵌记忆库来自[上游发布包](https://github.com/adevivo/ai-companion/releases/tag/v0.4.4%2Bmc1.21.11)中的原始 0.5.2。

在仓库根目录用 JDK 25、Git、curl 和 Python 3.12 执行。Java 和 javac 需来自同一个 JDK。脚本在临时目录还原固定版本源码并应用 upstream.patch，所有下载均验证 SHA-256。26.4.1 使用官方类名，直接通过 javac 编译。构建仅下载开发所需的官方 Java 版依赖，不启动游戏，不分发游戏 JAR。首次运行需要网络。

```sh
python port/build.py
python port/bundle.py --test
```

输出位于 port/build 下。构建对实际封装的外层 JAR 与嵌套引擎执行 JUnit，并对 26.4.1 类文件离线应用 Mixin、校验目标和字节码。测试工具使用独立 Mixin 服务，可能看到历史 Java 兼容级别警告。它不能验证 Fabric 实际加载顺序、世界运行、渲染和其他模组的共同注入。安装测试使用临时目录，检查重复安装、损坏文件和本机 HTTP 模拟接口。供个人使用的测试包仅在本地生成，Git 仓库不含游戏、二进制依赖、个人配置和存档。
