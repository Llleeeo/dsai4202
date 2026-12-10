# ConferenceChain v1 — 旧版命令行参考

基于区块链的会议注册与签到系统，按 **1–2 人组**要求实现。使用 Python 命令行操作；运行数据保存为 JSON，私钥保存在密码加密的钱包中。界面输出使用英文，便于课堂演示。

## 快速运行

**想自己操作系统，打开持续运行的交互菜单：**

```bash
python3 -m conference menu
```

首次自动创建一个三个模拟节点的新网络，随后每次加载已有数据。输入菜单编号即可创建钱包并注册、签到、挖矿确认、查询、查看待处理记录和验证区块链。每次成功操作都立即保存；输入 `0` 退出。

建议第一次按顺序体验：**1 注册 → 3 挖矿 → 2 签到 → 3 挖矿 → 4/5 查询**。输入密码时终端不显示字符，这是正常的。菜单和逐条命令默认共用 `data/network.json`。

也可以在菜单中打开之前 demo 保存的数据：

```bash
python3 -m conference --data data/verified-demo/network.json menu
```

**想自动检查整套流程，运行一键演示：**

要求 Python 3.10+。当前工作环境已安装依赖，可以直接运行演示：

```bash
python3 -m conference demo
```

演示会创建 Alice、Bob、Carol，完成注册、签到、两类查询、篡改拒绝、重复签到拒绝、动态难度上调与下调，以及保存后重新加载验证。每次默认使用新的 `data/demo-*` 目录，不覆盖旧数据。实际运行约几秒，具体取决于机器速度。

新环境安装：

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m conference demo
```

运行测试：

```bash
python3 -m unittest discover -v
```

## 对照课程要求

来源：`Project_Assignment4-1.pdf` 第 14–23 页。

| 要求 | 实现位置 / 操作 |
| --- | --- |
| 每个参会者生成公私钥，私钥安全存入 wallet | `conference/crypto.py`；`wallet` 命令，RSA 2048、加密 PKCS8、文件权限 0600 |
| 姓名、email/唯一标识、公钥注册上链 | `registration()`；`register` 后 `mine` 确认 |
| 签到凭证包括 attendee ID、session ID、timestamp，并由私钥签名 | `attendance()`；RSA-PSS + SHA-256 |
| 广播签到记录到各节点待处理池 | `LocalNetwork.broadcast()`，默认 3 个独立节点状态 |
| 查询某位参会者参加的所有 sessions | `sessions --attendee ID` |
| 查询某个 session 的所有参会者 | `attendees --session SESSION` |
| 根据前一批区块耗时动态调整挖矿难度，20 分增强功能 | `Blockchain.difficulty_info()`；默认每 10 个区块调整 |

挖矿时重新验证签名，接收区块时再次验证签名、哈希连接和 PoW。虽然完整的矿工验证与奖励条目只标注给 3–4 人组，验证逻辑也有助于确保两人组系统正确；本版本没有实现矿工奖励，也没有加入仅针对 3–4 人组的额外两类查询。

## 手动操作

在项目根目录执行。`wallet`、`register`、`checkin` 会交互式询问钱包密码，不把密码放进命令参数。

```bash
# 1. 初始化三个模拟节点；重复 init 不会覆盖已有网络
python3 -m conference init

# 2. 创建钱包，记下输出中的完整 attendee_id
python3 -m conference wallet --out wallets/alice.pem

# 3. 注册广播到所有节点，然后入块确认
python3 -m conference register --wallet wallets/alice.pem --name Alice --email alice@example.edu
python3 -m conference pending
python3 -m conference mine

# 4. 私钥签名签到，再挖矿确认
python3 -m conference checkin --wallet wallets/alice.pem --session S1
python3 -m conference mine

# 5. 两类查询：把下方 ATTENDEE_ID 替换为第 2/3 步输出的完整 ID
python3 -m conference sessions --attendee ATTENDEE_ID
python3 -m conference attendees --session S1

# 6. 查看同步状态、验证全链、查看区块
python3 -m conference status
python3 -m conference validate
python3 -m conference chain
```

可通过全局 `--data` 参数选择独立网络。它放在子命令前：

```bash
python3 -m conference --data data/another-network.json init --difficulty 10 --interval 5 --target-seconds 0.5
python3 -m conference --data data/another-network.json status
```

`mine --node 1` 可以让第二个节点挖矿。签名记录 JSON 可通过 `submit --file RECORD.json` 广播，验签失败会返回非零退出码，且不修改网络文件。

## 数据流和设计

```text
encrypted wallet → private key signs registration / attendance
                 → broadcast to every simulated node's pending pool
                 → miner rechecks signatures and mines SHA-256 PoW
                 → peers validate and accept the block
                 → organizers query confirmed on-chain records
```

- **钱包：**RSA 私钥以密码加密 PKCS8 PEM 存储。公钥公开上链，attendee ID 是完整公钥 PEM 的 SHA-256 指纹。注册记录本身也需要签名。
- **交易：**`payload + signature + tx_id`。签名覆盖全部 payload，交易 ID 覆盖 payload 和签名；JSON 以排序后的紧凑 UTF-8 格式序列化，避免字段顺序导致不同哈希。
- **区块：**`index, previous_hash, timestamp, difficulty, nonce, miner, transactions, hash`。创世块另外绑定网络配置。每个普通区块的哈希覆盖除 `hash` 外的所有字段。
- **状态：**注册信息、出席集合都从已确认区块重建；查询不读取 pending 数据。注册确认前不能签到，同一参会者对同一 session 只能签到一次，重复 ID/email 会被拒绝。
- **持久化：**保存前验证全链和节点一致性；临时文件写入后原子替换 JSON。CLI 用文件锁串行化同一个网络的读写。重新加载时重放并验证全部区块和签名。

## 动态难度：如何解释

难度 `d` 表示哈希开头至少有 `d` 个 **二进制 0 位**，不是 `d` 个十六进制 `0` 字符：

```text
valid_hash < 2 ** (256 - d)
```

增加 1 bit，平均需要的哈希尝试次数约翻倍。默认每 `N = 10` 个普通区块调整一次：

```text
actual   = timestamp(latest_block) - timestamp(block_before_window)
expected = N × target_block_seconds
step     = trunc(log2(expected / max(actual, 1e-9)))
next_d   = clamp(previous_d + clamp(step, -4, +4), 1, 24)
```

`trunc` 向零取整，所以耗时比例落在 0.5 到 2 之间时维持难度，以降低波动。变化范围每批最多 4 bits，总难度在 1–24 bits 内。算出的难度应用到**下一块**，验证其他节点的区块时使用相同规则。

按区块时间戳差统计整批出块时间，包含等待交易和人为暂停的时间；`mining_seconds` 则单独记录当前块的计算耗时，两者含义不同。

演示使用较小参数：初始 4 bits、每 3 块调整、目标 0.5 秒/块，便于短时间展示两个方向。快速挖出前三块后难度上升；接下来每块前实际暂停 1.05 秒，使下一批变慢，难度下降。没有伪造演示时间戳。若机器严重繁忙导致快窗口也太慢，演示会明确失败，而不会输出假的成功结论。

## 演示证据与当前范围

每次 `demo` 输出目录包含：

- `demo-output.txt`：终端演示记录，可用于 PPT 截图或报告样例。
- `evidence.json`：查询结果、每块 PoW、难度调整耗时、负例和最终节点状态。
- `network.json`：完整三个节点状态，可用 `--data PATH validate` 独立验证。
- `tampered-attendance.json`：签名不匹配的负例。
- `wallets/*.pem`：演示钱包，密码固定为 `classroom-demo-only`，只用于虚构示例人物。

这是**单进程内的同步多节点模拟**，每个节点有独立链和 pending 池。没有真实网络通信、断网恢复、分叉选择或敌对网络共识。注册中的姓名/email 是自行声明；数字签名证明私钥持有者签署了签到内容，不证明本人实际到场。JSON 本身也不具备外部可信锚点：系统能检测保留原哈希/签名的篡改，但无法阻止拥有整个本地数据目录的人替换一条完整新链。

旧版课堂展示安排见 [LEGACY_DEMO.md](LEGACY_DEMO.md)。当前推荐使用项目根目录 README 中的 Studio v2。

## 参考来源

- 课程 `Project_Assignment4-1.pdf`，第 14–23 页：功能、评分与展示要求。
- [cryptography 官方 RSA 文档](https://cryptography.io/en/latest/hazmat/primitives/asymmetric/rsa/)：RSA 密钥生成、RSA-PSS 签名/验签、密码加密私钥序列化。代码调用库实现密码学操作。
- [Python hashlib 文档](https://docs.python.org/3/library/hashlib.html)：SHA-256。

报告中应据实填写成员分工、实际采用的外部资料和 AI 辅助情况，并遵循课程的相关规定。
