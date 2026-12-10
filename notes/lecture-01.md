# Lecture 1 · Introduction to E-Payment and Cryptocurrency

### Payment fundamentals

<b>What are the three problems of traditional payment?</b>

- lack of convenience
- lack of coverage
- lack of security

<b>What is E-payment?</b>

E-payment is a <b>financial exchange</b> that takes place online between buyers and sellers using <b>digital financial instruments</b>.

<b>Four advantages of E-payment</b>

- convenient, easy to recharge and suitable for online shopping
- immediate transactions
- avoid the risk of carrying large amounts of cash
- increasing acceptance by businesses

<b>Four weaknesses</b>

- cyber security risks
- non-anonymous transactions
- centralized credit-card/bank system
- increased business costs compared to cryptocurrency

<b>Two solutions</b>

- strengthen the supervision of networks and e-payment
- cryptocurrency based on blockchains

### Internet payment systems

- <b>OTP</b> — one-time password
- <b>2FA</b> — two-factor authentication

<b><u>Why is a USB security key more secure than OTP?</u></b>

USB security keys use <b><u>public-key cryptography</u></b>, provide <b><u>hardware-based private key protection</u></b> and are <b><u>resistant to phishing</u></b>.

<b>Three credit card risks</b>

- <b>Operational risk</b> → card stolen
- <b>Credit risk</b> → missing payment
- <b>Legal risk</b> → defective transaction

<b><u>What are the three objectives of SET (Secure Electronic Transaction)?</u></b>

- <b><u>ensure data security</u></b>
- <b><u>ensure the isolation of e-commerce participant information</u></b>
- <b><u>solve the multi-party authentication problem</u></b>

<b>Five participants</b>

- <b>Cardholder</b> → customer
- <b>Issuer</b> → customer’s financial institution
- <b>Merchant</b> → seller
- <b>Acquirer</b> → merchant’s financial institution
- <b>Certificate authority</b> → issues digital certificates

<b><u>SET 核心思想 · Information isolation</u></b>

- <b>OI</b> → order information → <b><u>merchant</u></b>
- <b>PI</b> → payment information → <b><u>bank</u></b>

<b>Why is SET not widely used?</b>

- complicated procedures
- high security threshold
- slow processing speed

<b><u>3D Secure definition</u></b>

3D Secure is a security protocol that adds an <b><u>additional authentication layer</u></b> to online card transactions.

<b>Three domains</b>

- <b>Acquirer domain</b> → merchant and merchant’s bank
- <b>Issuer domain</b> → cardholder and card-issuing bank
- <b>Interoperability domain</b> → infrastructure connecting the issuer and acquirer domains

### Mobile payment systems

<b><u>What is tokenization in mobile payment systems?</u></b>

Tokenization <b><u>replaces the actual card number with a virtual account number</u></b> to protect sensitive card information.

### Cryptocurrency

<b>What is cryptocurrency?</b>

Cryptocurrency is a digital asset that uses <b>distributed ledger or blockchain technology</b> to enable secure transactions.

<b>Six advantages</b>

- fast, safe and cheap
- ease of use and high portability
- untraceable
- decentralized nature
- transparent and neutral
- investment tool

<b>补充 · 如何理解 “untraceable”</b>

比特币的链上交易公开可追踪。链上以地址表示交易双方，地址一旦与身份关联，相关交易就可能追溯到个人。 [Bitcoin.org · Protect your privacy](https://bitcoin.org/en/protect-your-privacy)

<b><u>What is the main difference between Bitcoin and Ethereum?</u></b>

<b>Bitcoin</b> aims to <b><u>provide an alternative to fiat currencies</u></b>, while <b>Ethereum</b> acts as a <b><u>decentralized world computer that executes smart contracts</u></b>.

<b><u>What is Bitcoin mining?</u></b>

Bitcoin mining is the process of <b><u>recording transactions on the blockchain</u></b> and <b><u>introducing new bitcoins into circulation</u></b> by solving a <b>Proof of Work</b> problem.

<b>补充 · Proof of Work vs. Proof of Stake（课件 pp. 40–42）</b>

- <b>PoW · Bitcoin</b> — 矿工反复计算区块头的哈希，直到哈希值小于或等于目标值。其他节点可直接验证计算结果。 [Bitcoin Developer Reference](https://developer.bitcoin.org/reference/block_chain.html#block-headers)
- <b>PoS · Ethereum</b> — 验证者质押 ETH，协议按质押权重选出提议新区块的验证者，其他验证者检查区块并投票。 [Ethereum PoS FAQ](https://ethereum.org/developers/docs/consensus-mechanisms/pos/faqs/)

<b>课件第 42 页的对照图反映的是以太坊早期使用 PoW 的阶段。</b> Ethereum 主网于 2022 年 9 月 15 日通过 The Merge 切换至 PoS。 [Ethereum · The Merge](https://ethereum.org/roadmap/merge/)

---
