# ConferenceChain Studio：设计说明

## 模块

```text
Browser (static/index.html + app.js)
  ├─ WebCrypto signing / PBKDF2 + AES-GCM wallet download
  ├─ Attendee registration/check-in / local receipt verification
  └─ Token-authorized organizer controls
              ↓ signed public records / administrative requests
app.py (localhost HTTP server)
              ↓
cluster.py (simulated transport / per-node online state / event journal)
  ├─ Ledger node 0
  ├─ Ledger node 1
  └─ Ledger node 2
              ↓
ledger.py (schemas / signatures / session rules / PoW / retarget / work / proofs)

lab.py → isolated fixed/adaptive ledgers → actual measurements → charts / JSON
```

每节点有独立链、pending 与确认状态。广播按节点投递，记录个别失败；离线节点保留旧状态。它不是多个进程或真实网络。

## 交易

包装为 `payload, signature, tx_id`，严格验证字段。公共 payload 字段为 `type, network_id, timestamp_ms`；再加入注册、session 或签到字段。对排序后的紧凑 UTF-8 JSON 进行 RSA-PSS/SHA-256 签名，salt 32 字节，双方格式一致。交易 ID 覆盖 payload 与 signature。

注册自签，ID 是完整公钥 PEM 的 SHA-256。session 由创世配置绑定的 organizer 公钥验签。签到由已确认的参会者公钥验签，session/注册必须存在于前一区块，不能同块绕过。network ID 在签名内，拒绝跨网重放。每个 attendee/session 对最多一条确认签到。

## 钱包

浏览器生成 RSA 2048，导出 PKCS8，与个人信息、公钥一起加密。PBKDF2-SHA256 600000 次、随机 16-byte salt、AES-GCM 256、随机 12-byte IV。下载 `.ccwallet`；日常使用不可导出 CryptoKey。导入时做挑战签名检查公私钥匹配。密码、私钥、加密备份都不上传。

浏览器脚本仍是可信计算基础，恶意替换代码或控制主机可以危及密钥，不声称硬件钱包隔离。

## 区块和验证

普通块字段为 `height, prev, timestamp_ms, target, nonce, miner, tx_root, transactions, hash`。hash 覆盖 transactions/hash 之外的 header；tx_root 承诺有序交易 ID。Merkle 奇数层复制最后叶子，proof 带 index/count/sibling side。

PoW 为数值 `hash <= target`。每次候选头带当前毫秒时间，成功后不再改头。perf_counter 的挖矿耗时仅作诊断。接收端先检查字段、高度、链接、时间、应有 target、交易依赖及签名、Merkle 根、哈希和 PoW，全部通过才提交状态。

接收区块后重新验证剩余 pending，删除重复、冲突和超过确认容差的签到。磁盘读取完整重放；运行期确认状态缓存避免每次查询重做密码学验证。

## 难度与分支

每完成 N 块，统计窗口前一块到最新块的提交时间差，以有理数比例调整下一块整数 target。单轮比例约束 [1/4,4]，总难度也有边界。effective bits 只用于显示。

累计工作量为各普通块 `floor(2**256 / (target+1))` 之和。候选链必须同创世块、全链有效，且严格超过现链累计工作量才能替换。同工作量不随意切换；孤立分支交易重新验证后可回 pending。

恢复节点从在线节点最重链自行重放，检验恢复规则，不模拟敌对网络传播与竞争。

## 收据与实验

收据包含签名记录、公钥、header、Merkle 路径和 block hash。浏览器重新验证密码学校验，再单独检查该 hash 是否出现在连接节点的链上。包含关系不等于外部可信链归属，签名不等于物理到场证明。

实验每模式 60 块，每阶段 20 块，目标 60ms，窗口 5。限速曲线相同：稳态、降为 1/4、恢复。控制真实 nonce 循环，时间来自实际时钟，无预设成功 nonce。保存整阶段均值、后十块均值、绝对误差和每块数据。随机性与主机调度会影响结果，完整批次输出 JSON。取消会中断挖矿，不提交半成品块。
