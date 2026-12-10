# ConferenceChain Studio

[English](#english) · [中文](#中文)

## English

ConferenceChain Studio is a DSAI 4202 project for recording and verifying conference attendance. Attendees sign registrations and check-ins in the browser. Local ledger nodes confirm records, and organizers can look up attendance and verify Merkle receipts. The difficulty lab compares fixed and adaptive proof-of-work targets.

### Run locally

Requires Python 3.10 or later. From this directory, install the dependencies and start Studio.

```bash
python3 -m pip install -r requirements.txt
python3 -m conference studio
```

Open <http://127.0.0.1:8765>. The terminal prints a local organizer token for the organizer controls.

- [Project report](submission/report.pdf) · [Earlier report](submission/earlier-report.pdf)
- [Presentation PDF](submission/presentation.pdf) · [PowerPoint](submission/presentation.pptx)
- [Demo video](submission/demo.mp4) · [Experiment data and verification](submission/evidence/)

## 中文

DSAI 4202 两人组项目：参会者在浏览器保管私钥并签名，节点验证和确认记录，主办方查询出席记录。Studio 还支持 **Merkle 收据核验、节点离线追块、攻击拒绝、固定难度与自适应难度的真实挖矿对照实验**。

团队开发入口：[CONTRIBUTING.md](CONTRIBUTING.md)，包含启动、分支、提交和代码位置说明。

## 运行新版

在项目根目录运行：

```bash
python3 -m conference studio
```

然后打开 **http://127.0.0.1:8765**，保持终端运行。终端会打印一个 **Organizer token**，点击网页右上角 **Organizer access**，复制该 token 解锁会议管理、挖矿、节点控制和实验操作。普通参会者注册和签到不需要 token。

要求 Python 3.10+ 和 `cryptography`，当前电脑已安装。新环境运行 `python3 -m pip install -r requirements.txt` 安装依赖。应用不需要 Node.js、前端构建或云服务。

端口被占用或想创建独立排练网络时：

```bash
python3 -m conference studio --directory data/rehearsal --port 8766
```

不同目录代表不同网络，签名绑定 network ID，不能跨网重放。旧版 `data/network.json`、`data/demo-*` 和 PEM 钱包都保留，不会自动转换或覆盖。新版数据保存在 `data/studio/`，浏览器钱包使用 `.ccwallet` 格式；两者协议和文件格式有明确版本区别。

## 第一次操作

1. 打开 **Attendee wallet**，填写 Alice 的姓名、email 和至少 8 位密码，点击 **Create wallet & download backup**。保存下载的加密 `.ccwallet` 文件。
2. 点击 **Sign & submit registration**，此时是 pending，尚未确认。
3. 用终端 token 解锁 organizer controls，切换 **Network observatory**，点击 **Mine & broadcast**。Alice 的注册上链。
4. 回到 **Attendee wallet**，在 S1 点击 **Sign check-in**。浏览器用 Alice 的私钥签名，只上传公开信息与签名记录。
5. 再到 **Network observatory** 挖出一块，确认签到。
6. 在 **Organizer desk** 查询 Alice 的 sessions，或查询 S1 的参会者。
7. 点击记录旁的 **Receipt**，选择 **Verify locally**。浏览器重算交易 ID、RSA-PSS 签名、Merkle 路径、区块头哈希及 PoW。

同一页可以依次演示不同角色；主办方无需知道参会者的钱包密码。服务默认仅监听本机，当前不支持其他电脑直接通过局域网访问。

换人时点击 **Lock wallet**，再创建 Bob 或导入另一份备份。解锁私钥只留在标签页内存，刷新/关闭后需要重新导入。密码不发送给服务器，服务器不托管参会者私钥。

## 工作区

| 工作区 | 功能 |
| --- | --- |
| Attendee wallet | WebCrypto 密钥生成、加密备份、导入解锁、签名注册和签到、pending/confirmed 状态 |
| Organizer desk | 两类必需查询，附时间、区块和收据；创建主办方签名的 session |
| Network observatory | 独立节点链和 pending 池、PoW、离线恢复追块、五类隔离攻击探针、事件日志 |
| Difficulty lab | 固定/自适应目标共 120 个真实区块、限速下降与恢复、实时曲线和原始结果 |

初始网络创建 S1/S2/S3 三个示例 session，签到窗口为创建后 24 小时。过期后在 Organizer desk 创建新的 session 并挖矿确认。session 和注册都必须在前一区块确认，才能签到。

## 课程要求对照

依据 `Project_Assignment4-1.pdf` 第 14–23 页，两人组范围：

| 要求 | 新版实现 |
| --- | --- |
| 公私钥与安全 wallet | WebCrypto RSA-2048；PBKDF2-SHA256 600000 次派生 AES-256-GCM 密钥，加密 PKCS8 私钥和个人资料 |
| 姓名、email/唯一标识、公钥上链 | 自签注册；公钥 SHA-256 指纹绑定 attendee ID；重复身份/email 拒绝 |
| 签署 attendee/session/timestamp 凭证 | RSA-PSS/SHA-256，32 字节盐；同时绑定 network ID |
| 广播到节点 pending 池 | 在线节点独立接收和验证；记录真实接受/拒绝事件；离线节点不接收 |
| 查询某位参会者的全部 sessions | Organizer desk 第一类查询，只读已确认数据 |
| 查询某 session 的全部参会者 | 第二类查询，附出席收据 |
| 动态难度 20 分增强功能 | 根据历史窗口耗时按比例重算整数 target，附边界、调整限制和固定目标对照实验 |

矿工验证签名、Merkle 根和目标难度也已实现。矿工奖励和另外两类 3–4 人组查询不在本版本范围。

## 动态难度

PoW 条件为 `SHA256(header) <= target`。target 是 256 位整数，比特数仅用于展示，因此允许细调，不必按整位翻倍。header 承诺交易 Merkle root，nonce 循环不反复序列化整块交易。

```text
actual_ms   = latest.timestamp_ms - block_before_window.timestamp_ms
expected_ms = interval × target_seconds × 1000
factor      = clamp(actual_ms / expected_ms, 1/4, 4)
next_target = clamp(floor(previous_target × factor), hard_bound, easy_bound)
```

使用整数与有理数计算。节点独立重算下一块的 target，拒绝矿工自行降低难度。每次 nonce 尝试刷新 timestamp，由获胜哈希承诺；不会挖完后再改时间。窗口包含最后一块的实际挖矿过程。

普通网络默认每 10 块调整、目标 0.15 秒/块；操作等待也计入出块间隔。**Difficulty lab** 独立连续挖矿，每模式 60 块，目标 60ms，每 5 块调整。三个阶段各 20 块：稳态 → 哈希尝试速率上限降为 1/4 → 恢复。限速控制实际 nonce 循环，没有虚拟时间或预设成功结果。保留整阶段、最后十块均值和原始数据；PoW 有随机性，单轮不保证自适应结果总是更优。

## 验证边界

- 已确认状态缓存避免每次查询重做 RSA 验签；重新加载磁盘文件时完整重放验证。
- 收到有效区块后清理 pending 中重复、冲突、过期记录。候选链必须固定创世块、验证全部区块，并具有严格更高的**累计工作量**。
- session 由固定主办方公钥验签；管理 HTTP 请求另需 token，服务端执行权限校验。
- 提交签到时检查当前开放窗口和两分钟时钟容差，入块时检查交易与区块时间的确认容差。
- 收据证明交易与某个区块头的一致性；可信链归属仍需可信区块哈希。UI 单独显示本地网络锚定结果。
- 签名是私钥持有者的出席声明，不证明物理到场；姓名/email 自行申报，浏览器程序和本机属于信任边界。
- **三个节点在一个 Python 进程中独立验证，传输、离线与追块是模拟。**没有声称实现真实 P2P 网络或敌对网络共识。
- organizer token 保存在权限 0600 的文件中，并保护主办方钱包；本地文件拥有者仍能访问凭据。数据目录整体被替换时，也没有外部不可替换存证。

## 测试与证据

```bash
python3 -m unittest discover -v
```

可选真实浏览器回归：`scripts/qa_studio.py`，使用安装 Playwright 的开发环境和现有 `/usr/bin/google-chrome`。应用运行不需要这些测试依赖。

Organizer desk 的 **Export project evidence** 下载网络、验证结果、事件和实验数据，不含私钥或 token。完整实验也写入 `data/studio/experiments/lab-*.json`。

收据也能在关闭服务器后独立核验：

```bash
python3 -m conference verify-receipt --file receipt.json
```

如已有从可信节点独立取得的区块哈希，可附加 `--trusted-block-hash HASH` 检查锚定；没有外部锚点时输出会明确显示 `anchored: false`，不会把内部一致性当成可信链归属。

实验文件也包含每个实际挖出的区块头与创世配置，可以独立重放验证全部 120 块的 PoW、链接、难度调整和提交时间差：

```bash
python3 -m conference verify-lab --file data/studio/experiments/lab-RUN_ID.json
```

展示脚本和 PPT 建议：[docs/DEMO.md](docs/DEMO.md)。技术说明：[docs/DESIGN.md](docs/DESIGN.md)。旧命令行参考：[docs/LEGACY.md](docs/LEGACY.md)。

已完成的检查、实际实验数字和截图：[docs/VALIDATION.md](docs/VALIDATION.md)。

## 参考来源

- 课程 `Project_Assignment4-1.pdf` 第 14–23 页。
- [Bitcoin Developer Guide: Proof of Work](https://developer.bitcoin.org/devguide/block_chain.html#proof-of-work)：哈希 target、按耗时比例调整、区块头承诺。
- [MDN WebCrypto sign](https://developer.mozilla.org/en-US/docs/Web/API/SubtleCrypto/sign)：浏览器 RSA-PSS。
- [MDN WebCrypto deriveKey](https://developer.mozilla.org/en-US/docs/Web/API/SubtleCrypto/deriveKey)：PBKDF2 与 AES-GCM。
- [cryptography RSA 文档](https://cryptography.io/en/latest/hazmat/primitives/asymmetric/rsa/)：Python 签名验证。

最终报告需据实填写成员贡献和资料来源，并按课程要求说明 AI 辅助使用；请理解和核对所提交代码。
## 项目提交资料

- [项目报告](submission/report.pdf) · [早期报告](submission/earlier-report.pdf)
- [演示文稿 PDF](submission/presentation.pdf) · [PowerPoint](submission/presentation.pptx)
- [演示视频](submission/demo.mp4)
- [实验数据与验证记录](submission/evidence/)
