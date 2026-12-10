# Lecture 8 · Bitcoin Details

### Mining process

<b>Five steps of mining（课件 pp. 4–5）</b>

1. <b>Gather transactions</b> → collect and verify valid transactions from the mempool.
2. <b>Construct a block</b> → construct a candidate block containing a block header, a coinbase transaction and regular transactions.
3. <b>Solve the PoW puzzle</b> → search for a nonce that produces a valid block hash.
4. <b>Propagate the solved block</b> → broadcast the solved block to other nodes.
5. <b>Block confirmation</b> → other nodes verify the block and add it to their active chain if accepted.

<b><u>What is a mempool?</u></b>

A mempool is a temporary storage area in a node where valid, unconfirmed transactions wait to be included in a block.

<b>补充 · 课件挖矿例题（pp. 6–8）</b>

pp. 6–7 用 `0000` 前缀和 nonce 2 示意尝试、广播、重算、验证的流程。p. 8 给出可复算的另一组完整字符串。按照该页代码原样连接 version、previous hash、Merkle root、time、bits 和十进制 nonce，计算双 SHA-256。从 0 起第一次得到 `0000` 前缀时，<b>nonce 为 54,597</b>，结果为 `00006711aa9d6d13b8f56d8ef1960c2aeddfd5eb45b40210160a8bd67e399033`，共试 54,598 次。

<b>Coinbase transaction</b>

A coinbase transaction is the first transaction in a block, created by the miner to claim the block subsidy and transaction fees.

<b>Coinbase reward = subsidy + fees</b>。课件 p. 7 用补贴 3.125 BTC、费用 0.25 BTC，合计 $3.125+0.25=3.375$ BTC。

<b>Five challenges of coinbase transactions</b>

![Lecture 8 figure 1](figures/lecture-08-figure-01.png)

### Timestamp, nonce and difficulty

<b>Timestamp（课件 pp. 16–18）</b>

- <b>Lower bound</b> → greater than the median timestamp of the previous 11 blocks.
- <b>Upper bound</b> → no more than two hours ahead of the receiving node’s clock.

课件 p. 17 用的是较早的 network-adjusted time 表述。Bitcoin Core 27.0 起，这项检查使用节点系统时间。 [Bitcoin Core 27.0 release notes](https://bitcoincore.org/en/releases/27.0/)

<b><u>What if the miner runs out of nonce values?</u></b>

4-byte nonce 有 $4\times8=32$ bits，从 $0$ 到 $2^{32}-1$，一共 <b>$2^{32}$</b><b> 个值</b>。用完后改变其他数据，可以重新从 0 试。

- <b>Change the extraNonce</b> → coinbase 交易变动 → TXID 变动 → Merkle root 和 header 变动。
- <b>Update nTime</b> → 在时间规则允许的范围内改变 header 的时间戳。
- <b>Rebuild the candidate block</b> → 增减或重排交易以改变 Merkle root。 [Bitcoin Developer Reference · Block Headers](https://developer.bitcoin.org/reference/block_chain.html#block-headers)

<b><u>When and why does Bitcoin adjust mining difficulty?</u></b>

Bitcoin adjusts mining difficulty every 2,016 blocks to maintain an average block generation time of 10 minutes despite changes in network hash rate.

<b>nBits · Compact target</b>

nBits encodes the target threshold in base-256 scientific notation.

<b>nBits 是 4 bytes（32 bits），通常写成 8 个十六进制字符。</b> 读正常顺序的 nBits 时，前 \*\*1 byte（2 个十六进制字符）\*\*是指数 $E$，后 \*\*3 bytes（6 个十六进制字符）\*\*给出系数 $C$（这里按课件的正目标例题）。如果题目先给 raw header 里的小端序 bytes，先按 byte 倒序读出 nBits。

$$
T=C\cdot256^{E-3}.
$$

![Lecture 8 figure 2](figures/lecture-08-figure-02.png)

![Lecture 8 figure 3](figures/lecture-08-figure-03.png)

<b>补充 · nBits 两道例题（课件 pp. 20–21）</b>

| nBits | 指数 $E$ | 系数 $C$ 转十进制 | Target $T$ |
| --- | --- | --- | --- |
| 0x180375ff | 0x18 = 24 | 0x0375ff = $3\cdot256^2+117\cdot256+255=226{,}815$ | $226{,}815\cdot256^{21}=226{,}815\cdot2^{168}$ |
| 0x1b0404cb | 0x1b = 27 | 0x0404cb = $4\cdot256^2+4\cdot256+203=263{,}371$ | $263{,}371\cdot256^{24}$ |

<b>课件勘误（p. 21）</b> · 第二题的尾数应为 <b>263,371</b>。第一题用 0x040000 = $2^{18}$ 近似 0x0375ff 时，$T\approx2^{186}$，所以约试 $2^{70}$ 次。用精确 target 算，期望次数约 $1.36\times10^{21}$。 [Bitcoin Developer Reference · Target nBits](https://developer.bitcoin.org/reference/block_chain.html#target-nbits)

<b>补充 · Difficulty、hashrate 和调难度（课件 pp. 22–24）</b>

用 difficulty-1 的 target $T_1$ 当基准，$D=T_1/T$。目标越小，难度越高。若难度为 $D$，平均出块时间为 $t$ 秒，则估计全网算力 $R\approx D\cdot2^{32}/t$（hashes/s）。课件把 $t$ 设为 600 秒。例如 $D=2$ 时，$R\approx 2\cdot2^{32}/600=14.3$ MH/s。

预计一个调整周期为 $2016\times10=20{,}160$ 分钟，即 14 天。做题时先算时间比：

$$
T_{\mathrm{new}}\approx T_{\mathrm{old}}\cdot\frac{\text{实际用时}}{\text{预计用时}}.
$$

例如实际只用 7 天，$T_{\mathrm{new}}\approx T_{\mathrm{old}}/2$，难度约变为两倍。实际算法有调整幅度限制，取上一周期首尾区块时间戳的差。例如在高度 2016 调整时读取高度 0 和 2015 的时间。 [Bitcoin Developer Guide · Proof of Work](https://developer.bitcoin.org/devguide/block_chain.html#proof-of-work)

<b>Probability of finding a valid hash（课件 p. 25）</b>

![Lecture 8 figure 4](figures/lecture-08-figure-04.png)

<b>补充 · 单次成功率和前导零</b>

双 SHA-256 输出有 $2^{256}$ 种可能，数值从 $0$ 到 $2^{256}-1$。若条件为 $h\le T$，合格值包括 $0$ 和 $T$，一共有 $T+1$ 个。把哈希视为均匀随机，并把每次尝试视为独立，则

$$
p=\frac{T+1}{2^{256}},\qquad E[N]=\frac1p.
$$

$p$ 是单次成功率，$E[N]$ 是从第一次尝试数到首次成功为止的平均次数。p. 22 的 $R$ 表示 hashrate（hashes/s）。这里的分母 $2^{256}$ 是<b>哈希输出的总数</b>。

如果题目要求前 $k$ 个<b>二进制位</b>全是 0，$p=2^{-k}$，$E[N]=2^k$。一个十六进制字符占 4 bits，所以前 $z$ 个<b>十六进制</b>零等于前 $4z$ 个二进制零。

| 要求 | 固定为 0 的 bits | 成功率 | 平均尝试次数 |
| --- | --- | --- | --- |
| 1 binary zero | 1 | $2^{-1}$ | 2 |
| 4 binary zeros / 1 hex zero | 4 | $2^{-4}$ | 16 |
| 4 hex zeros（0000） | 16 | $2^{-16}$ | 65,536 |
| 5 hex zeros（00000） | 20 | $2^{-20}$ | 1,048,576 |

因此 p. 6 的 `0000` 有 $1/16^4=1/65{,}536$ 的单次成功概率。平均试 65,536 次，任何一轮搜索都可能提前或延后成功。

<b>What happens to transactions in stale blocks?</b>

![Lecture 8 figure 5](figures/lecture-08-figure-05.png)

<b>补充 · Stale block 的交易去哪里（课件 pp. 29–31）</b>

两个有效区块几乎同时发布时，部分节点会先看到不同分支。随后节点选择累计工作量较大的有效分支，另一分支上的区块会成为 <b>stale block</b>。

- <b>Coinbase</b>：奖励只属于包含该 coinbase 的有效链分支。区块离开当前链时，相应奖励也离开当前链的 UTXO 集。
- <b>普通交易</b>：若已出现在新主链上，就继续保持已确认。若未上链、仍有效且满足节点的 mempool 策略，可以回到 mempool；和新主链冲突的交易不会重新入池。 [Bitcoin Core · Reorg validation](https://github.com/bitcoin/bitcoin/blob/master/src/validation.cpp)

### Bitcoin Script

<b><u>What is Bitcoin Script?</u></b>

Bitcoin Script is a low-level, stack-based programming language used to define the conditions under which Bitcoin transaction outputs can be spent.

<b>Three purposes</b>

![Lecture 8 figure 6](figures/lecture-08-figure-06.png)

<b>Locking script vs. unlocking script</b>

![Lecture 8 figure 7](figures/lecture-08-figure-07.png)

<b>补充 · 锁定与解锁数据的位置（课件 pp. 33–36）</b>

\*\*Locking script（scriptPubKey）\*\*在旧交易的 output 中，规定这笔 UTXO 的花费条件。\*\*Unlocking script（scriptSig）\*\*属于花费这笔 UTXO 的新交易 input，提供用来满足条件的数据。SegWit 输入的签名等数据可以放进 witness。

<b>Stack-based architecture</b>

<b>LIFO（last in, first out）</b>。最后压入栈的项目位于栈顶，优先被操作。

<b>Five advantages and five disadvantages</b>

![Lecture 8 figure 8](figures/lecture-08-figure-08.png)

<b><u>Is Bitcoin Script Turing complete?</u></b>

Bitcoin Script is non-Turing-complete. Its lack of general loops and recursion helps keep script execution finite and predictable.

<b><u>How does P2PKH verify Bitcoin ownership?</u></b>

P2PKH verifies that the provided public key matches the public key hash in the locking script and that the digital signature is valid.

<b>补充 · P2PKH 逐步跑一次栈（课件 p. 34）</b>

以下用方括号表示栈，<b>右端是栈顶</b>。`sig` 是签名，`pubKey` 是花费者提供的公钥，`expectedHash` 是锁定脚本里保存的公钥哈希。

| 步骤 | 栈（从底到顶） | 动作 |
| --- | --- | --- |
| scriptSig | \[sig, pubKey\] | 压入签名、公钥。 |
| OP\_DUP | \[sig, pubKey, pubKey\] | 复制栈顶公钥。 |
| OP\_HASH160 | \[sig, pubKey, HASH160(pubKey)\] | 对公钥做 SHA-256 再做 RIPEMD-160，得到 20-byte 哈希。 |
| Push expectedHash | \[sig, pubKey, HASH160(pubKey), expectedHash\] | 压入旧输出指定的哈希。 |
| OP\_EQUALVERIFY | \[sig, pubKey\] | 取出两个哈希比较。相等继续，失败则停止。 |
| OP\_CHECKSIG | \[true\]（若验签通过） | 用公钥验证这笔交易的签名。 |

p. 34 的十六进制脚本开头 `76 A9 14` 分别是 OP\_DUP、OP\_HASH160、压入 20 bytes；结尾 `88 AC` 分别是 OP\_EQUALVERIFY、OP\_CHECKSIG。 [Bitcoin Developer Guide · P2PKH](https://developer.bitcoin.org/devguide/transactions.html#pay-to-public-key-hash-p2pkh)

<b>P2PK vs. P2PKH</b>

![Lecture 8 figure 9](figures/lecture-08-figure-09.png)

### Transaction fees and UTXOs

<b>Two types of fee calculation</b>

1. <b>Implicit transaction fee</b>：$\mathrm{fee}=\sum\mathrm{inputs}-\sum\mathrm{outputs}$。输入与输出用同一个单位，每个找零也计作输出。
2. <b>Fee rate</b>：$\mathrm{fee\ rate}=\mathrm{fee\ in\ sat}/\mathrm{vsize\ in\ vB}$。反过来，$\mathrm{fee\ in\ sat}=\mathrm{fee\ rate}\times\mathrm{vsize}$。

<b>补充 · 课件 p. 42 的三笔交易</b>

| 所在区块 | 旧输入 | 新输出 | 隐含手续费 |
| --- | --- | --- | --- |
| B56 | Alice 的 12.5 BTC | John 12 BTC | $12.5-12=0.5$ BTC |
| B57 | John 的 12 BTC | Alice 10 BTC + John 找零 2 BTC | $12-(10+2)=0$ BTC |
| B58 | John 的 2 BTC 找零 | Alice 2 BTC | $2-2=0$ BTC |

B56 的 coinbase 奖励是 $12.5+0.5=13$ BTC。这里的区块编号是课件用来讲交易引用和手续费的示意，正常 coinbase 输出须满足下面的成熟期规则。

p. 35 的找零题走同样的账。以该图忽略手续费的设定，100 输入拆成给 Bob 的 60 与给 Alice 的 40 找零。p. 61 画了三输入、两输出，费为 $x_1+x_2+x_3-y_1-y_2$。

<b>补充 · 按 sat/vB 计算（课件 pp. 43–45）</b>

费率是 4 sat/vB、交易大小是 141 vB，则费用为 $4\cdot141=564$ sat $=0.00000564$ BTC。p. 43 的 0.00000568 BTC 对应 568 sat。按页上给出的费率和大小精确相乘是 <b>564 sat</b>。法币换算会随汇率变化。

<b>Six factors affecting fee rate</b>

![Lecture 8 figure 10](figures/lecture-08-figure-10.png)

<b>UTXO advantages and challenges</b>

![Lecture 8 figure 11](figures/lecture-08-figure-11.png)

<b><u>What are dust UTXOs?</u></b>

Dust UTXOs are very small transaction outputs that may become economically unviable to spend because transaction fees are high relative to their values.

<b>补充 · 经济上划不划算</b>

例如，一个输出只有 300 sat，若费率为 5 sat/vB，把它加入一笔交易使大小多出 68 vB，额外费用约为 $5\cdot68=340$ sat，已经超过该输出的金额。实际成本随输入类型和费率变化。

### Bitcoin transaction types and serialization

<b>Five main Bitcoin transaction types（课件 pp. 51–54）</b>

![Lecture 8 figure 12](figures/lecture-08-figure-12.png)

<b>Legacy transaction</b>

Signature data is included in the main transaction serialization.

<b>SegWit transaction</b>

Witness data is separated and receives a 75% weight discount.

<b><u>What are the advantages of SegWit?</u></b>

SegWit reduces transaction virtual size by discounting witness data, addresses witness-related transaction malleability and facilitates layer-2 scaling solutions such as the Lightning Network.

<b>补充 · Malleability、txid 和 wtxid（课件 pp. 51–54）</b>

交易可塑性指的是支付的输入、输出及金额不变，但有效的序列化版本可以有不同的交易 ID。Legacy 的签名位于 scriptSig，属于算 txid 的字段。一个未确认的子交易如果引用了旧的 `txid:outputIndex`，而上链的是另一版本，就找不到它原来引用的输出。SegWit 把 witness 分离。<b>txid 排除 witness，wtxid 包含 witness</b>，所以只变 witness 时，txid 保持稳定。 [BIP 141 · Transaction ID](https://bips.dev/141/#transaction-id) · [Bitcoin Developer Guide · Transaction Malleability](https://developer.bitcoin.org/devguide/transactions.html#transaction-malleability)

<b>补充 · 75% 折扣和 vsize 怎么算</b>

普通 byte 按 4 个 weight units 计，witness 部分每 byte 按 1 个计。按 BIP 141，$\mathrm{weight}=3\cdot\mathrm{base\ size}+\mathrm{total\ size}$，$\mathrm{vsize}=\lceil\mathrm{weight}/4\rceil$。例如 base size 为 140 bytes、total size 为 240 bytes，weight 是 $3\cdot140+240=660$，vsize 是 165 vB。同费率下按 165 vB 算费。75% 是 witness 部分的权重折扣。 [BIP 141 · Transaction Size Calculations](https://bips.dev/141/#transaction-size-calculations)

<b>补充 · 读其他类型（课件 pp. 51–54）</b>

Taproot 使用 Schnorr 签名和脚本树。Multi-sig 是多签条件，例如 2-of-3。OP\_RETURN 输出用于携带数据。课件的 80-byte 说法来自较早的软件中继策略，Bitcoin Core 30.0 已调整默认策略。 [Bitcoin Core 30.0 · Policy](https://bitcoincore.org/en/releases/30.0/)

<b>补充 · Legacy 交易序列化和 CompactSize（课件 pp. 55–59）</b>

按顺序读：<b>nVersion → input count → inputs → output count → outputs → nLockTime</b>。交易外层的区块 transaction count 另外读取。

| 部分 | 字段 |
| --- | --- |
| 每个 input | 32-byte prevTxID → 4-byte output index → CompactSize 脚本长度 → scriptSig → 4-byte nSequence |
| 每个 output | 8-byte nValue（sat）→ CompactSize 脚本长度 → scriptPubKey |

| 整数 $n$ 的范围 | 总字节数 | 格式 |
| --- | --- | --- |
| 0–252 | 1 | 直接写一个 byte |
| 253–$2^{16}-1$ | 3 | FD + 2-byte little-endian $n$ |
| $2^{16}$–$2^{32}-1$ | 5 | FE + 4-byte little-endian $n$ |
| $2^{32}$–$2^{64}-1$ | 9 | FF + 8-byte little-endian $n$ |

例子：252 → `FC`；253 → `FD FD 00`；65,536 → `FE 00 00 01 00`；$2^{32}$ → `FF 00 00 00 00 01 00 00 00`。p. 55 最后一档从 $2^{32}$ 本身开始。 [Bitcoin Developer Reference · CompactSize](https://developer.bitcoin.org/reference/transactions.html#compactsize-unsigned-integers)

<b>nLockTime</b>

nLockTime is a 4-byte field that specifies the earliest time or block height at which a transaction can be included in the blockchain, when the lock time is enabled.

<b>补充 · 按区块高度还是按时间读（课件 pp. 57–58）</b>

- $0$ 表示无绝对锁定。若所有输入的 nSequence 都是 `0xffffffff`，这笔交易的绝对锁定也不起作用。
- 启用锁定时，$0<nLockTime<500{,}000{,}000$ 按高度解释。例如 $600{,}000$ 表示要超过该高度，最早可进第 <b>600,001</b> 块。
- $nLockTime\ge500{,}000{,}000$ 按 Unix 时间解释。例如 1514797200 对应 2018-01-01 09:00 UTC。按 BIP 113，比较的是上一链尖的 <b>Median Time Past</b>，并且要严格晚于该时间。 [Bitcoin Core · IsFinalTx](https://github.com/bitcoin/bitcoin/blob/master/src/consensus/tx_verify.cpp) · [BIP 113](https://bips.dev/113/)

<b>Coinbase dummy input（课件 pp. 60–63）</b>

Dummy 是占位。Coinbase 的唯一 input 用 <b>32 个 00</b> 表示空引用哈希，再用 <b>FF FF FF FF</b> 表示特殊 output index。输入脚本可含区块高度和矿工附加数据。创世区块早于 BIP 34，其脚本按历史格式解析。 [Bitcoin Developer Reference · Coinbase Input](https://developer.bitcoin.org/reference/transactions.html#coinbase-input-the-input-of-the-first-transaction-in-a-block)

<b><u>Why does Bitcoin impose a maturity rule?</u></b>

The coinbase maturity rule prevents miners from spending rewards prematurely, reducing risks associated with blockchain reorganizations and stale blocks.

第 $h$ 块的 coinbase 输出，最早能被第 $h+100$ 块中的交易花费。例如 $h=800$，最早在高度 900 花费。第 900 块连上后，包含原区块一起数是 $900-800+1=101$ 次确认。 [Bitcoin Core · Coinbase maturity check](https://github.com/bitcoin/bitcoin/blob/master/src/consensus/tx_verify.cpp)

### Genesis block and little-endian decoding

<b>Genesis block</b>

The genesis block is the first block in a blockchain, with block height zero and no previous block.

<b><u>Why is the previous block hash all zeros?</u></b>

Because the genesis block has no preceding block. The previous-block hash field is set to 32 zero bytes.

<b>Little endian</b>

Little endian 是一种 byte order，最低有效字节放在前面。手算时，把空格隔开的两个十六进制字符当成一个 byte，从最右边<b>逐组往左抄</b>。`F2` 作为一组原样抄。

<b>补充 · 创世区块 header（课件 pp. 66–68）</b>

| 字段 | 原始 hex | 读法或结果 |
| --- | --- | --- |
| nVersion | 01 00 00 00 | 00 00 00 01 → 1 |
| Previous block hash | 32 个 00 | 空前块引用 |
| Merkle root | 以 3B A3 ED FD 开头 | 按区块浏览器的显示顺序倒序为 4a5e1e4b… |
| nTime | 29 AB 5F 49 | 49 5F AB 29 → 1,231,006,505 → 2009-01-03 18:15:05 UTC |
| nBits | FF FF 00 1D | 1D 00 FF FF → C = 65,535，E = 29，$T=65{,}535\cdot256^{26}$ |
| nNonce | 1D AC 2B 7C | 7C 2B AC 1D → 2,083,236,893 |

header 共 80 bytes。按原始字节做双 SHA-256，再把结果改成通常的显示字节序，得到 `000000000019d6689c085ae165831e934ff763ae46a2a6c172b3f1b60a8ce26f`。按链上时间戳，p. 66 的日期应读为 <b>2009 年 1 月 3 日（UTC）</b>。 [Bitcoin Core · Mainnet genesis block](https://github.com/bitcoin/bitcoin/blob/master/src/kernel/chainparams.cpp)

<b>补充 · 创世区块 body 和 coinbase 输入（课件 pp. 69–71）</b>

header 后第一个 `01` 是区块的交易数，表示只有一笔 coinbase。交易里的 `01 00 00 00` 是 version 1，接着另一个 `01` 是输入数。dummy input 后的 `4D` 是脚本长度，十六转十为 $4\cdot16+13=77$ bytes。序列号之后的 `01` 是输出数。输出脚本长度 `43` 为 $4\cdot16+3=67$ bytes，末尾 `00 00 00 00` 是 nLockTime。整块大小为 $80+1+204=285$ bytes。

<b>补充 · 创世区块输出金额（课件 p. 71）</b>

原始 nValue 是 8 个 bytes：`00 F2 05 2A 01 00 00 00`。按第 8、7、6、5、4、3、2、1 组的顺序读，得到 `00 00 00 01 2A 05 F2 00`。

$$
0x12A05F200
=1\cdot256^4+42\cdot256^3+5\cdot256^2+242\cdot256
=5{,}000{,}000{,}000\text{ sat}.
$$

除以每 BTC 的 $100{,}000{,}000$ sat，得到 <b>50 BTC</b>。p. 71 的另一个金额换算是 $2{,}500{,}000{,}000$ sat $=25$ BTC。这笔创世区块输出的 50 BTC 是历史上的特殊情况，Bitcoin Core 不把它加入可花费的 UTXO 集。 [Bitcoin Core · Genesis block construction](https://github.com/bitcoin/bitcoin/blob/master/src/kernel/chainparams.cpp)
