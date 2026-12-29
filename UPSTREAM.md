# AI Companion 上游对接记录

目标环境为 **Minecraft Java 1.21.11，Fabric，AI Companion 0.4.4，Windows 单人集成服**。本页按上游发布标签的源码核对协议。桥接器在 HTTP 边界替换高层决策，原版 AI Companion 保留实体、任务队列、AltoClef 衍生任务和 Baritone 衍生寻路。此处的请求示例按源码合成。实际进服、寻路、采集、死亡和重载仍待游戏联调。

## 版本与来源

| 用途 | 固定来源 | 适用范围 |
| --- | --- | --- |
| 对接基线 | [7669e79e](https://github.com/adevivo/ai-companion/tree/7669e79e39e7e05307b48ffb55cd10fa1b01332f) · [发布页](https://github.com/adevivo/ai-companion/releases/tag/v0.4.4%2Bmc1.21.11) · [上游 JAR](https://github.com/adevivo/ai-companion/releases/download/v0.4.4%2Bmc1.21.11/aicompanion-0.4.4%2Bmc1.21.11.jar) | Minecraft Java 1.21.11、Java 21、Fabric Loader 0.17.2+、Fabric API、Architectury API 19.0.1+。上游构建选用 Fabric API 0.141.1+1.21.11。 |
| 默认分支对照 | [6bb1df1a](https://github.com/adevivo/ai-companion/tree/6bb1df1a06258ca712b66f1404dd05204f25b9c7) · [版本](https://github.com/adevivo/ai-companion/blob/6bb1df1a06258ca712b66f1404dd05204f25b9c7/aicompanion/gradle.properties) · [构建](https://github.com/adevivo/ai-companion/blob/6bb1df1a06258ca712b66f1404dd05204f25b9c7/aicompanion/build.gradle#L54) | 1.20.1 源码标记 0.3.1、Java 17、Fabric Loader 0.15.6、Fabric API 0.92.1+1.20.1，依赖 PlayerEngine 1.1.19 和另行准备的 memory 0.4.0。 |
| 1.20.1 既有玩家 | [CurseForge 文件表](https://www.curseforge.com/minecraft/mc-mods/ai-companion-fabric/files/all) | 可见 0.2.9，版本早于上面的 0.3.1。该文件的身份头和配置兼容性待单独验证。 |

上游归属 NeoVetta，模组清单标为 `LGPL-3.0-or-later`。上游 JAR 内嵌 PlayerEngine 与记忆库，构建还依赖另外暂存的库。0.1.0 主线只实现独立 HTTP 接口，未再分发上游二进制、素材或源码。发布页为 JAR 列出的摘要为 `sha256:10a0650c01ed62b21a9dd53c34651d0224310be82c53d90ca7f9dd2ffa562b3c`，此处记录原版接口调研。26.4.1 分支会单独下载并校验编译依赖，见 [移植说明](port/README.md)。[许可证](https://github.com/adevivo/ai-companion/blob/7669e79e39e7e05307b48ffb55cd10fa1b01332f/LICENSE) · [模组清单](https://github.com/adevivo/ai-companion/blob/7669e79e39e7e05307b48ffb55cd10fa1b01332f/aicompanion/src/main/resources/fabric.mod.json) · [构建版本](https://github.com/adevivo/ai-companion/blob/7669e79e39e7e05307b48ffb55cd10fa1b01332f/aicompanion/gradle.properties) · [依赖打包](https://github.com/adevivo/ai-companion/blob/7669e79e39e7e05307b48ffb55cd10fa1b01332f/aicompanion/build.gradle#L70-L95)

## Windows 单人对接

1. 使用独立游戏实例与可丢弃的私人存档。在游戏实例的 `mods` 放入上表所列 1.21.11 对应 Fabric API、Architectury API 和 AI Companion JAR。先退出游戏再合并[配置样例](examples/aicompanion.json)至该实例的 `config/aicompanion.json`，保留其余个人配置。单人集成服读同一个文件。[文件选择](https://github.com/adevivo/ai-companion/blob/7669e79e39e7e05307b48ffb55cd10fa1b01332f/aicompanion/src/main/java/com/neovetta/aicompanion/CompanionConfig.java#L53-L74) · [配置载入](https://github.com/adevivo/ai-companion/blob/7669e79e39e7e05307b48ffb55cd10fa1b01332f/aicompanion/src/main/java/com/neovetta/aicompanion/CompanionConfig.java#L947-L1013)
2. 按 [README](README.md) 选择 Windows 本机 mock 或通过现有受信任 SSH 本地转发连接 Mac，Windows 本地入口与 Mac 服务均为 `http://127.0.0.1:31415`。上游直接拼接 `/v1/chat/completions`，故 `llm.endpoint` 只填根地址。`llm.model="companion"` 供本桥识别请求。模型后端由桥端选择。游戏配置保持 `llm.apiKey=""`，使用没有设置上游 API 密钥覆盖项的独立游戏启动配置。[字段及环境优先级](https://github.com/adevivo/ai-companion/blob/7669e79e39e7e05307b48ffb55cd10fa1b01332f/aicompanion/src/main/java/com/neovetta/aicompanion/CompanionConfig.java#L1201-L1209) · [请求头](https://github.com/adevivo/ai-companion/blob/7669e79e39e7e05307b48ffb55cd10fa1b01332f/engine/common/src/main/java/com/player2/playerengine/player2api/utils/Player2HTTPUtils.java#L24-L40)
3. **显式设 `llm.clientBrain=false`。** 0.4.4 生成文件预设为 `true`。关掉后，集成服的每个实体各用自己的控制器。保留 `llm.useGrammar=true`，负的 `temperature` 和 `maxTokens` 让请求省略这两项。禁用 `embeddings.enabled`、`memory.enabled`、`memory.extractionEnabled`、`tts.enabled`，本轮无需向量、记忆提取或语音服务。[默认值](https://github.com/adevivo/ai-companion/blob/7669e79e39e7e05307b48ffb55cd10fa1b01332f/aicompanion/src/main/java/com/neovetta/aicompanion/CompanionConfig.java#L1273-L1288) · [服务开关](https://github.com/adevivo/ai-companion/blob/7669e79e39e7e05307b48ffb55cd10fa1b01332f/aicompanion/src/main/java/com/neovetta/aicompanion/CompanionConfig.java#L1015-L1061)
4. 首轮只创建一个伙伴。用玩家身份在私人测试存档内执行 `/companion spawn Astra`。生成时可能已触发问候。按样例在附近发 `@Astra: 你好`。单独确认并绑定该实体后再连接真实模型。第二个伙伴同样单独核对。切换存档或重建伙伴时先停桥并复核绑定。[出生流程](https://github.com/adevivo/ai-companion/blob/7669e79e39e7e05307b48ffb55cd10fa1b01332f/aicompanion/src/main/java/com/neovetta/aicompanion/CompanionCommands.java#L1218-L1236) · [前缀与寻址](https://github.com/adevivo/ai-companion/blob/7669e79e39e7e05307b48ffb55cd10fa1b01332f/engine/common/src/main/java/com/player2/playerengine/player2api/manager/ConversationManager.java#L279-L330)

独立专用服另读 `config/aicompanion-server.json`。若未来使用私有独服，`brain.mode` 取 `server`，`llm`、`memory`、`embeddings` 嵌入 `brain.whenServer`，回环转发入口应在运行独服的机器上。独服和单人配置结构有差异，当前示例只面向单人。[独服映射](https://github.com/adevivo/ai-companion/blob/7669e79e39e7e05307b48ffb55cd10fa1b01332f/aicompanion/src/main/java/com/neovetta/aicompanion/CompanionConfig.java#L320-L390) · [还原运行配置](https://github.com/adevivo/ai-companion/blob/7669e79e39e7e05307b48ffb55cd10fa1b01332f/aicompanion/src/main/java/com/neovetta/aicompanion/CompanionConfig.java#L441-L469)

## 模组真实主回合格式

- `POST /v1/chat/completions`，`Content-Type` 和 `Accept` 均为 `application/json; charset=utf-8`。`x-grok-conv-id: aicompanion-<UUID>` 是上游的会话缓存路由提示。上游只在非空 key 时加 Bearer 头。[请求路径和路由](https://github.com/adevivo/ai-companion/blob/7669e79e39e7e05307b48ffb55cd10fa1b01332f/engine/common/src/main/java/com/player2/playerengine/player2api/Player2APIService.java#L104-L157) · [HTTP](https://github.com/adevivo/ai-companion/blob/7669e79e39e7e05307b48ffb55cd10fa1b01332f/engine/common/src/main/java/com/player2/playerengine/player2api/utils/HTTPUtils.java#L41-L98)
- `messages[].content` 是字符串。旧的 assistant 消息可为空串，也可能有多条 system。最后一条 user 的文本通常含 `userMessage`、`reminders`、`worldStatus`、`agentStatus`、`gameDebugMessages`、`memories`，其中提醒、调试和记忆字段可省略。上游以 Map 遍历拼接文本，键无引号、每一项后含逗号、值可跨行，内层不符合严格 JSON。桥接时整条按不可信文本处理。[上下文封装](https://github.com/adevivo/ai-companion/blob/7669e79e39e7e05307b48ffb55cd10fa1b01332f/engine/common/src/main/java/com/player2/playerengine/player2api/ConversationHistory.java#L580-L606) · [文本拼接](https://github.com/adevivo/ai-companion/blob/7669e79e39e7e05307b48ffb55cd10fa1b01332f/engine/common/src/main/java/com/player2/playerengine/player2api/status/ObjectStatus.java#L16-L24)
- 上游允许省略空模型名、负温度与非正的 `max_tokens`。普通回合开启 `useGrammar` 后请求 `response_format.type=json_object`。当前接口要求 `model=companion`，接收非流式主回合，输入的温度、令牌参数不决定 CLI 模型和配额。[请求参数](https://github.com/adevivo/ai-companion/blob/7669e79e39e7e05307b48ffb55cd10fa1b01332f/engine/common/src/main/java/com/player2/playerengine/player2api/Player2APIService.java#L380-L406) · [主回合](https://github.com/adevivo/ai-companion/blob/7669e79e39e7e05307b48ffb55cd10fa1b01332f/engine/common/src/main/java/com/player2/playerengine/player2api/Player2APIService.java#L520-L562) · [桥端校验](protocol.py)

下面是删减过的合成请求体。实际 system 提示含人格、技能和有效命令列表。

```json
{
  "model": "companion",
  "messages": [
    {
      "role": "system",
      "content": "这是一个虚构的私人沙盒。"
    },
    {
      "role": "user",
      "content": "{\nuserMessage : \"采集十个原木\",\nworldStatus : \"林地\",\nagentStatus : \"背包中没有原木\",\n}"
    }
  ],
  "response_format": {
    "type": "json_object"
  }
}
```

客户端读取 HTTP 200 的 `choices[0].message.content`，再将其字符串解析为对象。`reason` 填简短行动依据，`command` 每轮一条游戏指令，`message` 为对话。空命令保留当前动作，`stop` 表示中止。问候回合可以由上游覆盖命令。以下仅展示字段格式。[动作契约](https://github.com/adevivo/ai-companion/blob/7669e79e39e7e05307b48ffb55cd10fa1b01332f/engine/common/src/main/java/com/player2/playerengine/player2api/Prompts.java#L61-L81) · [返回解析](https://github.com/adevivo/ai-companion/blob/7669e79e39e7e05307b48ffb55cd10fa1b01332f/engine/common/src/main/java/com/player2/playerengine/player2api/Player2APIService.java#L619-L645) · [动作交付](https://github.com/adevivo/ai-companion/blob/7669e79e39e7e05307b48ffb55cd10fa1b01332f/engine/common/src/main/java/com/player2/playerengine/player2api/AgentConversationData.java#L256-L309)

```json
{
  "choices": [
    {
      "index": 0,
      "finish_reason": "stop",
      "message": {
        "role": "assistant",
        "content": "{\"reason\":\"采集目标\",\"command\":\"get log 10\",\"message\":\"我去收集原木。\"}"
      }
    }
  ]
}
```

## 多伙伴、历史与任务边界

| 场景 | 源码可确定的行为 | 对接约束 |
| --- | --- | --- |
| 两个伙伴 | [名单](https://github.com/adevivo/ai-companion/blob/7669e79e39e7e05307b48ffb55cd10fa1b01332f/aicompanion/src/main/java/com/neovetta/aicompanion/CompanionConfig.java#L955-L991)支持各自的人格与名称。`llm.endpoint` 和 `llm.model` 全局共享。[本地控制器](https://github.com/adevivo/ai-companion/blob/7669e79e39e7e05307b48ffb55cd10fa1b01332f/engine/common/src/main/java/com/player2/playerengine/PlayerEngineController.java#L155) [绑定伙伴实体](https://github.com/adevivo/ai-companion/blob/7669e79e39e7e05307b48ffb55cd10fa1b01332f/aicompanion/src/main/java/com/neovetta/aicompanion/entity/CompanionEntity.java#L927-L931)，[各自建服务对象](https://github.com/adevivo/ai-companion/blob/7669e79e39e7e05307b48ffb55cd10fa1b01332f/engine/common/src/main/java/com/player2/playerengine/PlayerEngineController.java#L531-L533)，优先采用实体 UUID，取不到时缓存随机 UUID。 | 模型按服务端事先绑定的 UUID 选择。聊天文字、名字和客户端模型字段都不能证明身份。 |
| 客户端思考 | [客户端服务](https://github.com/adevivo/ai-companion/blob/7669e79e39e7e05307b48ffb55cd10fa1b01332f/aicompanion/src/main/java/com/neovetta/aicompanion/client/ClientBrain.java#L321-L330) 属于静态单例，没有实体控制器。即使 [模组内部网络包](https://github.com/adevivo/ai-companion/blob/7669e79e39e7e05307b48ffb55cd10fa1b01332f/engine/common/src/main/java/com/player2/playerengine/player2api/brain/BrainWire.java#L105-L113) 带伙伴 UUID，HTTP 仍会共用随机标识。 | 保持服务端思考。若未来需客户端思考，应给上游加窄补丁，按伙伴传递可靠路由。 |
| 重新进世界 | [停放与恢复](https://github.com/adevivo/ai-companion/blob/7669e79e39e7e05307b48ffb55cd10fa1b01332f/aicompanion/src/main/java/com/neovetta/aicompanion/CompanionParking.java#L193-L209) 从 NBT 恢复原 UUID。[死亡](https://github.com/adevivo/ai-companion/blob/7669e79e39e7e05307b48ffb55cd10fa1b01332f/aicompanion/src/main/java/com/neovetta/aicompanion/entity/CompanionEntity.java#L860-L874) 与 [移除](https://github.com/adevivo/ai-companion/blob/7669e79e39e7e05307b48ffb55cd10fa1b01332f/aicompanion/src/main/java/com/neovetta/aicompanion/CompanionCommands.java#L710-L719) 清理队列，重新生成的实体具有新 UUID。 | 同一存档正常恢复时预期原绑定可用，死亡重建后逐个重新核对与绑定。 |
| 换世界与记忆 | [回合上下文](https://github.com/adevivo/ai-companion/blob/7669e79e39e7e05307b48ffb55cd10fa1b01332f/engine/common/src/main/java/com/player2/playerengine/player2api/AgentConversationData.java#L210-L225) 的世界和拥有者标识未作为稳定独立 HTTP 头传入。[上游历史](https://github.com/adevivo/ai-companion/blob/7669e79e39e7e05307b48ffb55cd10fa1b01332f/engine/common/src/main/java/com/player2/playerengine/player2api/ConversationHistory.java#L54-L90) 按拥有者和伙伴名落盘。[复制存档也复制世界标识](https://github.com/adevivo/ai-companion/blob/7669e79e39e7e05307b48ffb55cd10fa1b01332f/engine/common/src/main/java/com/player2/playerengine/player2api/WorldIdentity.java#L35-L46)。 | 样例关闭 `server.persistHistory`。每个存档使用独立名单和桥进程。复制世界或需要长期身份时，还需要独立世界绑定机制，单靠缓存头无法证明世界或拥有者。 |
| 互相说话 | [同伴转发](https://github.com/adevivo/ai-companion/blob/7669e79e39e7e05307b48ffb55cd10fa1b01332f/engine/common/src/main/java/com/player2/playerengine/player2api/manager/ConversationManager.java#L643-L680) 受 `server.aiCrossTalk` 控制，开启后每次转发都可能再调用模型。 | 样例关闭互聊及陌生人触发，保留 `@` 前缀。上游的自主回合限额会被新发言重置，不能充当两伙伴的总对话上限。 |

## 超时、额外请求和后续验证

- [轮次调度](https://github.com/adevivo/ai-companion/blob/7669e79e39e7e05307b48ffb55cd10fa1b01332f/engine/common/src/main/java/com/player2/playerengine/player2api/manager/ConversationManager.java#L750-L783) 把准备好的会话分配给空闲执行器。[LLM 线程](https://github.com/adevivo/ai-companion/blob/7669e79e39e7e05307b48ffb55cd10fa1b01332f/engine/common/src/main/java/com/player2/playerengine/player2api/LLMCompleter.java#L26-L78) 负责普通生成，[回合状态](https://github.com/adevivo/ai-companion/blob/7669e79e39e7e05307b48ffb55cd10fa1b01332f/engine/common/src/main/java/com/player2/playerengine/player2api/AgentConversationData.java#L145-L186) 防止同一伙伴重入，玩家消息可让部分自主旧动作作废。设置 `llm.maxConcurrentRequests=1` 会串行等待，后来者排队。Java 的 `llm.timeoutMs=90000` 是套接字读超时，建议把桥端总耗时控制在其内。上游清理世界时会[重置忙碌标志](https://github.com/adevivo/ai-companion/blob/7669e79e39e7e05307b48ffb55cd10fa1b01332f/engine/common/src/main/java/com/player2/playerengine/player2api/LLMCompleter.java#L96-L107)，不保证远端工作随之取消。切换世界前先结束旧请求。游戏帧率、首动作与底层移动能否持续仍需实机核验。
- 样例把 `llm.maxRequests` 设为 20，`server.thinkThrottleSeconds` 设为 5，`server.maxAutonomousTurns` 设为 1（0 代表无限）。[限流期的新消息](https://github.com/adevivo/ai-companion/blob/7669e79e39e7e05307b48ffb55cd10fa1b01332f/engine/common/src/main/java/com/player2/playerengine/player2api/AgentConversationData.java#L147-L163) 会排队。[自主任务期间到达的玩家消息](https://github.com/adevivo/ai-companion/blob/7669e79e39e7e05307b48ffb55cd10fa1b01332f/engine/common/src/main/java/com/player2/playerengine/player2api/AgentConversationData.java#L435-L445) 会令上游丢弃该次自主决策。上游在 JSON 格式错时可能重试、切换 `json_schema` 或排入纠错回合。[模组请求计数](https://github.com/adevivo/ai-companion/blob/7669e79e39e7e05307b48ffb55cd10fa1b01332f/engine/common/src/main/java/com/player2/playerengine/player2api/Player2APIService.java#L237-L251) 按游戏会话共享，桥端预算独立生效。[限额说明](https://github.com/adevivo/ai-companion/blob/7669e79e39e7e05307b48ffb55cd10fa1b01332f/aicompanion/src/main/java/com/neovetta/aicompanion/CompanionConfig.java#L1292-L1296) · [拒绝与重试](https://github.com/adevivo/ai-companion/blob/7669e79e39e7e05307b48ffb55cd10fa1b01332f/engine/common/src/main/java/com/player2/playerengine/player2api/Player2APIService.java#L135-L149) · [自主回合](https://github.com/adevivo/ai-companion/blob/7669e79e39e7e05307b48ffb55cd10fa1b01332f/engine/common/src/main/java/com/player2/playerengine/player2api/AgentConversationData.java#L592-L596)
- 上游还会请求记忆提取、纯文本建筑计划和会话摘要。辅助任务会共用同一请求头。关闭向量与记忆提取后，[超过 64 条历史的压缩](https://github.com/adevivo/ai-companion/blob/7669e79e39e7e05307b48ffb55cd10fa1b01332f/engine/common/src/main/java/com/player2/playerengine/player2api/ConversationHistory.java#L145-L177) 仍会在后台尝试文本摘要，失败可能丢失早期上下文。当前主回合支持上游固定的 `json_schema` 回退。通用文本、建筑 DSL 和向量接口未提供。[其他调用](https://github.com/adevivo/ai-companion/blob/7669e79e39e7e05307b48ffb55cd10fa1b01332f/engine/common/src/main/java/com/player2/playerengine/player2api/Player2APIService.java#L785-L836) · [记忆提取](https://github.com/adevivo/ai-companion/blob/7669e79e39e7e05307b48ffb55cd10fa1b01332f/engine/common/src/main/java/com/player2/playerengine/player2api/brain/LocalBrainTransport.java#L59-L70)
- 后续私有存档验证应对照模型回复、实体背包/任务反馈和时间戳，分别记录首次动作与任务完成。另测读档保留、重生成改绑、两个伙伴交错发言、超时后恢复、重复触发和拒绝错误路由。模型回复含 `get log 10` 仅能证明产生了高层选择。
