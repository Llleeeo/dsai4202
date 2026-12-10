# Lecture 10 · Ethereum, DeFi and NFT

### 1. Ethereum and Smart Contracts（pp. 2–28）

<b><u>What is Ethereum?</u></b>

Ethereum is an open-source, globally decentralized computing infrastructure that executes programs called smart contracts.

<b><u>What is EVM?</u></b>

The Ethereum Virtual Machine is a global decentralized computer that executes smart contracts in the form of EVM bytecode.

<b><u>What is Turing completeness?</u></b>

A Turing-complete system has the ability to perform any computable computation, given sufficient resources.

<b>补充 · Turing completeness 和 gas（pp. 5、12、19）</b>

Turing completeness 说的是 EVM 能表达怎样的计算。实际执行的一笔交易受 gas limit 约束，循环或其他操作用尽 gas 时执行会停止。

<b>Ethereum uses an account-based model with two types of accounts</b>

![Lecture 10 figure 1](figures/lecture-10-figure-01.png)

<b><u>What are the four components of an Ethereum account?</u></b>

- <b>Nonce</b> → tracks transaction sequence or contract creation count.
- <b>Balance</b> → stores ETH balance.
- <b>Code</b> → stores smart contract code.
- <b>Storage</b> → stores contract state variables.

<b>补充 · 怎样读账户字段（pp. 6–8）</b>

EOA（externally owned account）由私钥控制，nonce 记录该账户发出并被链纳入的交易数。合约账户由代码控制，执行由交易或调用触发。合约账户也有 nonce 字段，可用于记录创建其他合约的次数。p. 8 表格里的 “No nonce” 容易误读，协议层的合约账户同样有 nonce。协议层账户状态里的 code 和 storage 分别用 `codeHash` 和 `storageRoot` 表示。 [Ethereum Accounts](https://ethereum.org/developers/docs/accounts/)

<b><u>What is a smart contract?</u></b>

Smart contracts are immutable computer programs that run deterministically in the context of an EVM as part of the Ethereum protocol.

<b>补充 · Five stages of smart contract flow（pp. 10–11）</b>

1. <b>Development</b> → 用 Solidity 编写状态变量、函数和访问控制。
2. <b>Testing</b> → 在本地或测试环境验证正常和失败路径。
3. <b>Deployment</b> → 编译得到 bytecode 和 ABI，发部署交易，生成合约地址。
4. <b>Interaction</b> → 查询合约状态，或通过链上交易调用合约并更新状态。
5. <b>Maintenance</b> → 监控运行。采用 proxy 的系统可以通过更新代理指向来切换逻辑。

<b>Five stages of smart contract flow</b>

![Lecture 10 figure 2](figures/lecture-10-figure-02.png)

<b><u>What is an Ethereum transaction?</u></b>

An Ethereum transaction is an action initiated by an externally owned account (EOA) that can change the blockchain state or trigger smart contract execution in the EVM.

<b>补充 · Transaction fields（pp. 15–17）</b>

- `nonce` 给发送者的交易排序，`to` 指定接收地址，`value` 表示转移的 ETH，底层以 wei 计。
- `data` 可携带部署代码，或携带合约函数选择器及编码参数。
- `gasLimit` 是最多可消耗的 gas 数量。课件的 `gasPrice` 对应 legacy 交易。EIP-1559 类型交易写入 `maxFeePerGas` 和 `maxPriorityFeePerGas`。
- 课件的 `v, r, s` 是传统 ECDSA 签名字段。签名供节点验证发送者。 [Ethereum Transactions](https://ethereum.org/developers/docs/transactions/) · [EIP-1559](https://eips.ethereum.org/EIPS/eip-1559)

<b><u>What is transaction atomicity?</u></b>

Transaction atomicity means that a transaction either executes successfully in its entirety or all its execution state changes are reverted upon failure. Gas consumed during execution is still charged.

<b>补充 · 怎样判断回滚（p. 18）</b>

交易已上链而顶层执行失败时，本次执行产生的合约状态变化和随执行发生的转账会回滚。发送者仍支付已经消耗的 gas，账户 nonce 也会推进。

<b><u>What is a deployment transaction?</u></b>

A deployment transaction is a special Ethereum transaction that creates a new smart contract on the blockchain.

<b>补充 · 怎样识别部署交易（pp. 13、22–23）</b>

1. 部署交易的 `to` 留空，对应区块浏览器显示的 `Contract Creation`。`0x000…000` 则是一个具体地址。
2. `data` 携带 creation code 和编码后的 constructor 参数。部署时运行初始化代码，把它返回的 runtime bytecode 存入新合约账户。
3. 交易回执可查到新合约的地址。部署后，应用可用 ABI 编码函数调用和解码结果。 [Ethereum Transactions](https://ethereum.org/developers/docs/transactions/)

<b>Five key characteristics</b>

![Lecture 10 figure 3](figures/lecture-10-figure-03.png)

<b>补充 · 怎样区分读取合约和写入合约（pp. 14、24–25）</b>

- <b>Read</b> → 钱包或应用可用 `eth_call` 查询，例如 `getAge()` 或 `ownerOf(tokenId)`。节点会执行模拟查询，结果不写入链上，查询者无需支付链上 gas 费。
- <b>Write</b> → 要把状态变动提交上链，需要交易，例如 `setAge(...)`、转代币或 mint NFT。交易的 EVM 执行要计 gas。

<b><u>What is a withdraw transaction?</u></b>

A withdraw transaction moves ETH or tokens from a smart contract or staking mechanism back to a user’s EOA.

<b><u>What is a SELFDESTRUCT transaction?</u></b>

<b>补充 · 课件旧版描述和现行规则（pp. 27–28）</b>

课件的旧版描述说，调用 `SELFDESTRUCT` 会把剩余 ETH 转到指定地址，并删除合约 code 和 storage。之前的交易历史仍保留在链上。按 EIP-6780，如果合约在较早的交易中创建，`SELFDESTRUCT` 会终止该次执行并处理 ETH 余额转移，合约代码和存储会保留。合约在创建它的同一笔交易中执行该指令时，仍可按旧规则删除。 [EIP-6780](https://eips.ethereum.org/EIPS/eip-6780)

<b><u>What is gas?</u></b>

A unit measuring computational work in Ethereum.

<b><u>Why is gas needed?</u></b>

Gas limits computational resource consumption, prevents unlimited execution and charges users for computational work.

<b><u>What happens if the gas limit is exceeded?</u></b>

- An out-of-gas exception is thrown.
- If the transaction fails at the top level, its execution state changes are reverted.
- ETH spent on gas is not refunded. A top-level out-of-gas failure consumes the supplied gas budget.

<b>补充 · 怎样手算部署费和总支付金额（p. 23）</b>

<b>Gas used</b> 是实际用量，<b>gas limit</b> 是用量上限，<b>gas price</b> 是每单位的单价。课件给出实际用量 168,353 gas、单价 2 Gwei/gas、交易附带 2 ETH。

1. $\text{Fee}=168{,}353\times 2=336{,}706\ \text{Gwei}$。
2. $1\ \text{ETH}=10^9\ \text{Gwei}=10^{18}\ \text{wei}$，所以 $336{,}706\div 10^9=0.000336706\ \text{ETH}$。
3. 若交易成功，`value` 与执行费相加，发送者共支出 $2+0.000336706=2.000336706\ \text{ETH}$。

<b>补充 · EIP-1559 怎样算单价（p. 17 字段补充）</b>

每单位实际价格取 `maxFeePerGas` 和 $\text{base fee}+\text{max priority fee}$ 中较小的值。若 $21{,}000$ gas、base fee 10、priority fee 上限 2、总单价上限 11（均为 Gwei/gas），则实际单价为 $\min(11,10+2)=11$ Gwei/gas。执行费为 $21{,}000\times 11=231{,}000$ Gwei，即 $0.000231$ ETH。每单位的 10 Gwei 是 base fee，会销毁。剩余 1 Gwei 是实际小费。 [Ethereum Gas](https://ethereum.org/developers/docs/gas/) · [EIP-1559](https://eips.ethereum.org/EIPS/eip-1559)

### 2. 补充 · Decentralized Finance（pp. 29–48）

<b><u>What is DeFi?</u></b>

Decentralized finance uses blockchain applications and smart contracts to deliver financial services such as trading, lending and borrowing. 用户可以通过钱包访问协议，链上的规则和记录可供检查，不同协议也可以组合使用（<b>composability</b>）。

- <b>TVL · Total Value Locked</b> → 协议中锁定资产按指定计价单位计算的总价值。资产价格变化可以带动 TVL 变化。
- <b>ERC-20</b> → 可互换代币的接口标准，例如 `balanceOf`、`transfer` 和 `approve`。Wrapped token 可以在另一条链或协议中表示原有资产，例如 WBTC 用 ERC-20 表示对 BTC 的敞口。 [ERC-20](https://eips.ethereum.org/EIPS/eip-20)

<b><u>How does an AMM differ from an order book?</u></b>

| Mechanism | How a trade happens | How price is determined |
| --- | --- | --- |
| Order book | 系统撮合买单和卖单 | 挂单价格和可成交数量 |
| AMM · Automated Market Maker | 交易者与 liquidity pool 交换资产 | 合约公式和池内储备 |

Liquidity providers（LPs）向池里存入资产，并可按协议规则获得费用分成。课件列举 constant product、constant sum、hybrid 和 weighted AMM。下面使用 Uniswap v2 所采用的 constant-product 模型。 [Uniswap AMM](https://developers.uniswap.org/docs/get-started/concepts/how-uniswap-works)

<b>补充 · Constant-product AMM 与四组 slippage 手算（pp. 38–39）</b>

令池中有 $x$ 个 X 和 $y$ 个 Y，初始 $k=xy$。以下忽略手续费。买走 $q$ 个 X 后，X 储备变成 $x-q$。为保持乘积，Y 储备必须变成 $y'=k/(x-q)$。因此买家付 $y'-y$ 个 Y。

- 交易前 spot price $P_0=y/x$，单位是 Y per X。
- 平均成交价 $P_{\mathrm{avg}}=(y'-y)/q=y/(x-q)$。
- 课件表里的价格偏差百分比为 $(P_{\mathrm{avg}}-P_0)/P_0\times100\%$。

以浅池买 10 X 为例，$100\times 10=1000$。买后 X 剩 $100-10=90$，所以 Y 储备是 $1000/90\approx11.1111$。实际付 $11.1111-10\approx1.1111$ Y，平均每个 X 花 $1.1111/10\approx0.1111$ Y。初始 spot price 是 $10/100=0.1000$，按未四舍五入的数计算，价格偏差约 11.11%。

| Initial reserves (X, Y) | Buy X | Y reserve after trade | Y to pay | Average Y per X | Price deviation |
| --- | --- | --- | --- | --- | --- |
| 100, 10 | 1 | 1000/99 ≈ 10.1010 | 0.1010 | 0.1010 | 1.01% |
| 100, 10 | 10 | 1000/90 ≈ 11.1111 | 1.1111 | 0.1111 | 11.11% |
| 1000, 100 | 1 | 100000/999 ≈ 100.1001 | 0.1001 | 0.1001 | 0.10% |
| 1000, 100 | 10 | 100000/990 ≈ 101.0101 | 1.0101 | 0.1010 | 1.01% |

两池的初始 spot price 都是 0.1000 Y/X。买同样数量时，深池交易占储备的比例较小，平均成交价更接近初始价格。这里量化的是自身交易产生的 <b>price impact</b>，课件表格称为 slippage。实际下单时，slippage也常专指报价与最终成交价的差异。 [Uniswap · Price Impact vs Price Slippage](https://support.uniswap.org/hc/en-us/articles/8643794102669-Price-Impact-vs-Price-Slippage)

<b><u>How does an over-collateralized loan work?</u></b>

借款人锁定价值高于借款的抵押品。抵押率低于协议给定的清算线时，头寸可能被清算。还款后可按协议规则释放抵押品。

<b>补充 · 抵押率和清算价格（p. 45）</b>

课件例子锁定 0.025 ETH、借 1 DAI，图中 ETH 价格约为 212.60 USD，最低抵押率为 150%。按题中 1 DAI 约等于 1 USD，并假设债务保持 1 DAI。

1. 抵押品价值 $=0.025\times212.60=5.315$ USD。
2. 抵押率 $=5.315/1\times100\%=531.5\%$，与图中基于未显示小数位的约 531.499% 一致。
3. 到达清算线所需的抵押价值 $=1\times150\%=1.50$ USD。设 ETH 清算线价格为 $P$，解 $0.025P=1.50$，得到 $P=60$ USD/ETH。
4. 在该示例价格下，若只按 150% 最低抵押率反推，理论最大债务约为 $5.315/1.5=3.5433$ DAI。

<b><u>How does a flash loan work?</u></b>

Flash loans let a user borrow and repay principal plus any fee within a single transaction. 未在交易结束前按规则归还时，借款操作会随交易回滚，交易仍会消耗 gas。它依赖 transaction atomicity（p. 46）。

<b>补充 · 交易排序、价格风险和监测（pp. 40–42、47–48）</b>

- <b>Sandwich risk</b> → 交易排序可能让用户的成交条件恶化。最小收款量或最大支付量可限制用户接受的偏离。
- 借贷协议如果依赖容易剧烈波动的单一即时价格，可能错误估值抵押品及债务。可使用独立或时间加权的价格输入，并加上异常价格检查。
- 协议间组合会增加监测和合规的复杂度。课件列出的应对思路包括链上分析、交易监测和限额。

### 3. 补充 · Non-Fungible Tokens（pp. 49–61）

<b><u>What is an NFT?</u></b>

An NFT is a non-fungible token whose ownership is recorded on a blockchain. 以 ERC-721 为例，在同一条链上用合约地址和 token ID 定位一个 NFT。链上记录描述 token 的归属。关联图片、文件、版权和访问权限按项目及授权条款另行决定。

<b><u>What is the difference between ERC-721 and ERC-1155?</u></b>

| Standard | What it represents | Ownership or balance |
| --- | --- | --- |
| ERC-721 | 一份合约可有多个不同的 NFT，每个 token ID 对应单个 token | `ownerOf(tokenId)` 查询该 token 的持有者 |
| ERC-1155 | 同一个合约容纳多种 token ID，每个 ID 可有不同供应量，可表示独特或可互换的资产 | `balanceOf(account, id)` 查某个账户持有该 ID 的数量，支持 batch transfer |

[ERC-721](https://eips.ethereum.org/EIPS/eip-721) · [ERC-1155](https://eips.ethereum.org/EIPS/eip-1155)

<b>补充 · Mint、交易和使用场景（pp. 50–61）</b>

- <b>Mint</b> 由合约创建 token 并分配给持有者。<b>Transfer</b> 更新持有者。经过授权的交易平台可以按成交规则转移 token 并结算付款。
- 课件用数字艺术和 CryptoKitties 展示收藏品、游戏资产和交易。健康数据部分讨论的是控制或记录访问权限的应用构想，敏感内容通常需要链下管理。
- 核心挑战包括确认时间和手续费、隐私、metadata 或链下文件能否持续访问，以及不同链或平台之间的互操作性。
