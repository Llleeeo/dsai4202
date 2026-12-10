# Lecture 7 · Cryptocurrency and Bitcoin Introduction

### Cryptocurrency

<b><u>What is cryptocurrency?</u></b>

Cryptocurrency is a digital payment system that does not rely on banks to verify transactions. It uses a decentralized system to record transactions and issue new units.

<b>Eight features of cryptocurrency（课件 pp. 6–7）</b>

- Decentralization
- Security
- Transparency
- Anonymity
- Limited supply
- Global accessibility
- Low transaction fees
- Programmability

<b>补充 · Bitcoin 地址和隐私</b>

课件用 anonymity 概括隐私特性。Bitcoin 更准确的说法是 <b>pseudonymity（假名性）</b>，链上用地址表示参与方。地址一旦和个人身份关联，相关公开交易就可能被追踪。 [Bitcoin.org · Protect your privacy](https://bitcoin.org/en/protect-your-privacy)

<b>Four types of cryptocurrency wallets（课件 p. 10）</b>

| Wallet | Meaning |
| --- | --- |
| Custodial wallet | 第三方替用户保管私钥。 |
| Cold wallet | 私钥在离线环境中保存。 |
| Hot wallet | 私钥由联网设备上的钱包管理。 |
| Paper wallet | 用纸张记录密钥材料。 |

<b>Five pros listed in the lecture</b>

- Private and secure
- Decentralized, immutable and transparent
- Inflation hedge
- Faster settlement
- Easy transactions

<b>Four cons</b>

- Cybersecurity issues
- Price volatility
- Scalability
- Less awareness

### Blockchain and block structure

<b><u>What is a blockchain?</u></b>

A blockchain is a distributed ledger consisting of a growing list of blocks linked together using cryptographic hashes.

- <b>Application</b> → records transactions and digital signatures.
- <b>Data structure (ledger)</b> → stores transactions in cryptographically linked blocks.
- <b>Consensus</b> → ensures agreement on a consistent ledger among network nodes.

<b>补充 · Permissionless 和 permissioned（课件 p. 21）</b>

Permissionless 网络允许任何参与者按规则竞争添加区块，例如 Bitcoin。Permissioned 网络把添加区块的权限交给获准的参与者。

<b>Six fields of the Bitcoin block header（课件 pp. 17–18、38）</b>

| Field | Size | Purpose |
| --- | --- | --- |
| Version | 4 B | Specifies the block version. |
| Previous block hash | 32 B | Links to the previous block header. |
| Merkle root | 32 B | Commits to the block’s transactions. |
| Timestamp | 4 B | Records the block time. |
| Target / nBits | 4 B | Encodes the PoW target in compact form. |
| Nonce | 4 B | A variable miners change to search for a valid hash. |

<b>大小计算</b>：$4+32+32+4+4+4=80$ bytes。课件图中的 magic number、block size 和 transaction counter 都在这六个 header 字段之外。 [Bitcoin Developer Reference · Block Headers](https://developer.bitcoin.org/reference/block_chain.html#block-headers)

<b>Three important mining parameters</b>

- Target
- Nonce
- Timestamp

<b><u>How does blockchain ensure data integrity?</u></b>

Each block contains the cryptographic hash of the previous block’s header. Modifying a transaction changes its block’s Merkle root and consequently the block header hash. Later blocks refer to their predecessors’ header hashes, so the change disrupts the links and would require new proof of work for a competing valid history.

### Proof of work and mining

<b><u>What is proof of work?</u></b>

Proof of work is a consensus mechanism in which miners perform computational work to find a valid block hash that satisfies a difficulty target.

<b>Mining process</b>

![Lecture 7 figure 1](figures/lecture-07-figure-01.png)

<b>补充 · 挖矿步骤和 target（课件 pp. 19、23–24、29）</b>

1. 矿工选择有效交易，加入 coinbase 交易，计算 Merkle root 后构建候选区块头。
2. 尝试不同的 nonce，反复对 header 做双 SHA-256，直到所得 256 位哈希值满足 $h\le T$。
3. 找到符合 target 的哈希后广播候选区块。其他节点可以直接重算哈希，并分别验证交易和其他区块规则。 [Bitcoin Developer Reference · Target nBits](https://developer.bitcoin.org/reference/block_chain.html#target-nbits)

<b>Target increasing → valid hash range larger → mining difficulty lower</b>。课件 p. 29 的示意条件是 $h<2^{186}$。假设哈希输出在 $2^{256}$ 个值中均匀分布，单次成功率为 $2^{186}/2^{256}=2^{-70}$。

例如紧凑值 `0x1d00ffff` 的指数是 $0\mathrm{x}1d=29$，系数是 $0\mathrm{x}00ffff$。展开的 target 是 $0\mathrm{x}00ffff\times256^{29-3}$。

<b>补充 · PoW 字符串例题重算（课件 p. 24）</b>

按课件的简化规则，直接在 `Vincent sends 5 BTC to Alice` 后拼十进制 nonce，做一次 SHA-256，目标为哈希的十六进制显示以 `00` 开头。两个十六进制零对应八个零 bit，因此在输出均匀的模型下，单次成功率为 $1/2^8=1/256$。

| Nonce | SHA-256 开头 | 通过？ |
| --- | --- | --- |
| 0 | 1157f912… | 否 |
| 1 | d47ff343… | 否 |
| 2 | 62cf9b09… | 否 |
| 508 | 00bbcfb6… | 是 |

<b>课件勘误（p. 24）</b> · 用课件给出的原字符串复算，nonce 2 的结果以 62 开头。由 0 逐个试到 508 时，首次出现 00 开头的结果。这个例题是单次 SHA-256 的字符串演示，Bitcoin 的区块工作量证明使用 80-byte header 的双 SHA-256。

<b><u>What is the longest chain rule?</u></b>

Nodes adopt the valid blockchain with the greatest cumulative proof of work as the accepted blockchain.

<b><u>How does Bitcoin resolve a temporary fork?</u></b>

Nodes may temporarily build on one valid branch when competing blocks arrive. When one valid branch accumulates more proof of work, nodes adopt it, and the other branch’s blocks leave the active chain. At equal work, which branch a node sees first can affect its initial choice. [Bitcoin Developer Guide · Block Chain](https://developer.bitcoin.org/devguide/block_chain.html)

### Bitcoin incentives and UTXOs

<b>Mining reward = block subsidy + transaction fees</b>

<b>补充 · 减半、单位和区块高度（课件 pp. 33、39）</b>

$1$ BTC $=100{,}000{,}000$ sat。每 $210{,}000$ 块减半一次。若区块高度为 $H$，减半次数是 $k=\lfloor H/210000\rfloor$，补贴为 $\lfloor 5{,}000{,}000{,}000/2^k\rfloor$ sat。

- 初始补贴 50 BTC，依次减半得到 25、12.5、6.25、3.125 BTC。
- 例如高度 $840{,}000$ 对应 $k=4$，所以补贴是 $50/2^4=3.125$ BTC。若该块交易费合计 0.25 BTC，合计可领取 $3.125+0.25=3.375$ BTC。
- 按平均约 10 分钟一块，$210000\times10$ 分钟约等于 4 年。第 33 次减半后按 sat 向下取整得零，起始高度为 $33\times210000=6{,}930{,}000$，预计约在 2140 年。 [Bitcoin Core · GetBlockSubsidy](https://github.com/bitcoin/bitcoin/blob/master/src/validation.cpp)

<b><u>Why will miners continue mining after 2140?</u></b>

Miners can still receive transaction fees as incentives after the block subsidy decreases to zero.

<b><u>What is a UTXO?</u></b>

A UTXO is an unspent transaction output that can be used as an input to a new transaction.

<b><u>How does the UTXO set prevent double spending?</u></b>

Nodes check whether each transaction input references an existing UTXO. If the referenced output has already been spent, the same output is no longer available to spend on that chain.

<b>补充 · 怎样读 input、output 和找零（课件 pp. 39–44）</b>

输入用 <b>(prevTxID, outputIndex)</b> 找到上一笔交易的具体输出，索引从 0 开始。每个旧输出要作为输入整笔消耗。付给收款人的金额和返给自己的找零都各自新建输出。全节点还检查签名或其他解锁数据是否符合旧输出的锁定条件。

$$
\text{Transaction fee}=\sum\text{inputs}-\sum\text{outputs}
$$

课件 p. 41 的交易链用 K 表示 1,000 sat。按箭头追踪每笔交易：

| TxID | 输入（K sat） | 新输出（K sat） | 费用（K sat） |
| --- | --- | --- | --- |
| 0 | A 120 | B 50 + C 60 | 10 |
| 1 | B 50 | D 40 | 10 |
| 2 | C 60 | E 30 + F 20 | 10 |
| 3 | D 40 | G 20 + D 找零 10 | 10 |
| 4 | E 30 | H 20 | 10 |
| 5 | F 20 | I 10 | 10 |
| 6 | H 20 + I 10 | J 20 | 10 |

<b>看两种题型</b>：TxID 3 整笔花掉 D 的 40K，扣掉付款 20K 和手续费 10K，再产生一笔 10K 的找零。TxID 6 把两个 UTXO 合成输入，费用是 $(20+10)-20=10$K。图末端可继续花的输出是 G 20K、D 10K、J 20K，共 50K sat，另有 7 笔费用共 70K sat，加起来等于起点的 120K sat。 [Bitcoin Developer Guide · Transaction Propagation](https://developer.bitcoin.org/devguide/block_chain.html#transaction-propagation)

<b>课件图例（pp. 41、44）</b> · p. 41 的绿色框是 <b>UTXO</b>，橙色框是 <b>spent output</b>。p. 44 的「私钥加密／公钥解密」写法应理解成<b>用私钥签名，再按锁定脚本要求用公钥验签</b>。

### Merkle tree

A Merkle tree is a hash-based data structure in which each leaf node is a hash of data and each non-leaf node is a hash of its children.

<b>Main purpose</b>

Efficiently verify the integrity and inclusion of transactions without downloading all transaction data.

<b>Why does Bitcoin use Merkle trees?</b>

- <b>Data integrity</b> → changes in transaction data change the Merkle root.
- <b>Efficient verification</b> → transactions can be checked for inclusion using a small set of hashes.
- <b>Storage efficiency</b> → old block data can be pruned while retaining necessary verification information.

<b>补充 · 自底向上建树（课件 pp. 46–51）</b>

每一层从左到右配对，用 $H(\text{left}\parallel\text{right})$ 算父节点。$\parallel$ 表示拼接。Bitcoin 在某一层遇到奇数个节点且还需要配对时，复制该层最后一个哈希。Bitcoin 的父节点用两个子哈希的完整内部字节序拼接后做 <b>双 SHA-256</b>。验证某叶子时，只需要该叶子、每层的 sibling 及其左右方向，以及可信区块头里的 Merkle root。 [Bitcoin Developer Reference · Merkle Trees](https://developer.bitcoin.org/reference/block_chain.html#merkle-trees)

<b>补充 · 例题 1 · 验证 41b6（课件 p. 48）</b>

![Lecture 7 figure 2](figures/lecture-07-figure-02.jpg)

课件第 48 页的 Merkle Tree 原图。

| 层 | 当前节点 | Sibling 的方向和值 | 左到右拼接 | 父节点 |
| --- | --- | --- | --- | --- |
| 1 | 41b6 | 右 a8c0 | 41b6 ‖ a8c0 | 8fca |
| 2 | 8fca | 右 1013 | 8fca ‖ 1013 | 87fd |
| 3 | 87fd | 左 b5fb | b5fb ‖ 87fd | 7460 |
| 4 | 7460 | 右 f94a | 7460 ‖ f94a | da07 |

<b>Merkle Path</b> 是 `[a8c0, 1013, b5fb, f94a]`，sibling 的方向依次是右、右、左、右。第三层当前节点在右边，先写 `b5fb` 再写 `87fd`。最终得到的根 `da07` 应和题目给出的根比对。

图中的 4 个字符是完整哈希的前缀。按原例题的代码，把以 `41b6` 和 `a8c0` 开头的两个完整 <b>64 字符十六进制字符串</b>拼接，做一次 SHA-256，得到以 `8fca72ca` 开头的结果。按同样方法用原例题的 11 个完整叶哈希复算，最后得到 `da077841eb5708e1235bcf939140cfcfd2bbee22413f253977fc55d4371a3305`。 [原例题代码](https://github.com/jeremythen/simple-merkle-tree-implementation/blob/main/index.js)

<b>为什么四层</b>：11 个叶子复制最后一个 `3ebc` 后配成 6 对，下一层得 3 个节点，再复制末尾的 `fcc1` 得 2 个父节点，最后 2 个合成根。各轮输入与输出数量是 11 → 6 → 3 → 2 → 1。

<b>补充 · 例题 2 · ASCII 手算哈希（课件 p. 49）</b>

课件给的简化函数是 `sum(ord(char) for char in input) % 100`。把每个字符转成它的 ASCII 编码，求和后模 100，再把结果写成两位十六进制。字母 A、B、C、D 的十进制编码是 65、66、67、68，所以叶子为 `41, 42, 43, 44`。数字字符 `'0'` 的 ASCII 是 48，`'4'` 就是 $48+4=52$。

| 要算的节点 | 拼接字符串 | ASCII 编码和取模 | 结果 |
| --- | --- | --- | --- |
| A、B 的父节点 | 4142 | $(52+49+52+50)\bmod100=3$ | 03 |
| C、D 的父节点 | 4344 | $(52+51+52+52)\bmod100=7$ | 07 |
| 根节点 | 0307 | $(48+51+48+55)\bmod100=2$ | 02 |

<b>验 B</b>：先用 `B → 42` 与左侧的 `41` 拼成 `4142`，得到 `03`。再与右侧的 `07` 拼成 `0307`，得到已知根 `02`。因此 B 的路径是 `[41, 07]`，方向为左、右。

### Double spending and confirmations

<b><u>What is the double-spending problem?</u></b>

Double spending is the problem of attempting to spend the same digital currency more than once.

<b>补充 · Confirmation 是什么，为什么有 +1（课件 pp. 54–57）</b>

确认次数就是从<b>交易所在区块</b>一直数到<b>当前链顶</b>，包括交易所在区块。刚广播还没上链时是 0 次。第一次上链是 1 次。之后每接一个区块，就多 1 次。

| 交易所在高度 $N$ | 当前高度 $H$ | 交易后面有几块 | 确认次数 |
| --- | --- | --- | --- |
| 100 | 100 | 0 | 1 |
| 100 | 101 | 1 | 2 |
| 100 | 105 | 5 | 6 |

$$
\text{Confirmations}=H-N+1,\qquad
H=N+m-1\quad\text{（达到 }m\text{ 次确认时）}.
$$

需要 6 次确认时，先等交易被包含，再等 5 个新区块。课件的「约一小时」是按平均 10 分钟一块、并假设较快被收录的粗略估计。实际等待时间会变。确认越多，该交易在当前累计工作量最大的有效链上就埋得越深。 [Bitcoin Developer Guide · Verifying Payment](https://developer.bitcoin.org/devguide/payment_processing.html#verifying-payment)

<b>51% attack</b>

A 51% attack occurs when an attacker gains control of more than half of the network’s total computing power or hashrate.

<b>Possible effects</b>

- Reverse their own recent transactions
- Perform double spending
- Prevent or delay transaction confirmation
- Dominate block production

全节点仍按原有规则检查交易授权和区块有效性。累计工作量决定的是在<b>有效分支</b>中选择哪一条。 [Bitcoin Developer Guide · Proof of Work](https://developer.bitcoin.org/devguide/block_chain.html#proof-of-work)

<b>Three defenses against a 51% attack</b>

- <b>Decentralized mining</b> → distributes computing power among many independent miners.
- <b>Proof-of-work difficulty</b> → makes acquiring sufficient computing power costly.
- <b>Community vigilance</b> → monitors mining pool concentration and discourages excessive dominance.

### Mining pools and the Bitcoin P2P network

<b><u>What is a mining pool?</u></b>

A mining pool is a collaborative network of miners who combine their computing power to mine blocks and distribute rewards according to their contributions.

<b>补充 · Hashrate distribution 怎么读（课件 p. 63）</b>

Hashrate 是每秒尝试的哈希次数。Hashrate distribution 是各矿池占全网算力的份额。若全网是 $100$ EH/s，矿池 A 有 $30$ EH/s，份额就是 $30/100=30\%$。在出块条件相同的简化模型下，下一块由它找到的概率约为 30%。短期实际出块比例会波动。

课件 p. 63 的 <b>3D 历史截图</b>里，前三个矿池份额分别为 25.43%、20.04%、18.32%，合计 $25.43+20.04+18.32=63.79\%$。这里的 3D 表示三天的统计窗口。

<b>Stratum protocol</b>

- <b>Low latency</b> → faster mining job updates.
- <b>Reduced bandwidth</b> → more efficient communication.
- <b>Security</b> → can support encrypted connections, depending on the protocol version and deployment.
- <b>Scalability</b> → supports large numbers of miners.

Stratum 在矿机和矿池之间发送挖矿任务并接收算力贡献证明（shares）。Stratum V2 的远程连接使用经过认证的加密。 [Stratum V2 · Protocol Security](https://stratumprotocol.org/specification/04-protocol-security/)

<b><u>What is P2P network architecture?</u></b>

A P2P network is a decentralized network in which nodes communicate directly with peers and share the responsibility of providing network services.

<b>补充 · 新节点怎样找到 peers（课件 p. 65）</b>

可用 DNS seeds 获得初始节点 IP，也可以连接已知节点地址。连上初始节点后，再从已连接的 peers 获得更多地址。 [Bitcoin Developer Guide · Peer Discovery](https://developer.bitcoin.org/devguide/p2p_network.html#peer-discovery)

<b>Types of Bitcoin nodes（课件 pp. 66–67）</b>

![Lecture 7 figure 3](figures/lecture-07-figure-03.png)

<b>补充 · Full node、pruned node 和 SPV（课件 pp. 66–67）</b>

| 角色 | 主要工作 |
| --- | --- |
| Full node | 独立验证区块和交易。Archival full node 保存完整历史。 |
| Pruned full node | 同样进行全量验证，之后可删除旧区块文件以节省空间。 |
| Mining node | 组织候选区块并协调挖矿，找到新区块后广播。 |
| Listening / relay node | 接受入站连接，并向 peers 转发或提供数据。 |
| SPV / lightweight node | 使用区块头与 Merkle proof 检查交易是否在区块中，由全节点提供必要的交易数据。 |

这些角色可重叠，例如一个 full node 同时可以监听入站连接并中继数据。 [Bitcoin Developer Guide · P2P Network](https://developer.bitcoin.org/devguide/p2p_network.html)

<b><u>What is the gossip protocol?</u></b>

The gossip protocol is a decentralized flooding mechanism in which nodes propagate transactions or blocks to their peers, which validate and relay the information to their own peers.

<b>Four steps of the gossip protocol</b>

1. A node generates a transaction or block.
2. It broadcasts the information to neighboring nodes.
3. Neighboring nodes validate the information.
4. Valid information is relayed to their neighbors until it propagates throughout the network.

<b>Three trade-offs</b>

- <b>Latency</b> → propagation is fast but not instantaneous.
- <b>Redundancy</b> → nodes may receive the same message multiple times.
- <b>Bandwidth</b> → repeated relaying can consume significant network bandwidth.

---
