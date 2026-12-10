# Lecture 5 · E-Payment Protocols

### Elliptic curve cryptography (ECC)

<b><u>What is elliptic curve cryptography?</u></b>

Elliptic curve cryptography is a public-key cryptography approach based on the computational difficulty of the elliptic curve discrete logarithm problem.

- <b>ECDH</b> → establish a shared secret key
- <b>ECDSA</b> → generate and verify digital signatures

<b>Weierstrass equation</b>

![Lecture 5 figure 1](figures/lecture-05-figure-01.png)

<b>补充 · 曲线方程与参数（课件 p. 7）</b>

在素数域 $\mathbb F_p$ 中，$y^2\equiv x^3+ax+b\pmod p$。$p$ 是坐标取模用的质数，$a,b$ 是曲线系数。先确认 $4a^3+27b^2\not\equiv0\pmod p$，再把候选点 $(x,y)$ 代入方程，检查左右余数是否相等。

<b>Elliptic curve discrete logarithm problem</b>

$$
P=kG
$$

- <b>$G$</b> → base point / generator point
- <b>$k$</b> → private key
- <b>$P$</b> → public key point

<b><u>Define ECDLP.</u></b>

Given two elliptic curve points $G$ and $P=kG$, the elliptic curve discrete logarithm problem is the computationally difficult task of determining the integer $k$.

<b>补充 · Point addition 和 point doubling 的几何图（课件 pp. 8–9）</b>

- <b>加点 </b><b>$P+Q$</b>：经过 $P,Q$ 画直线，取曲线上的第三个交点 $R'$，再关于 $x$ 轴反射，得到 $P+Q=-R'$。
- <b>倍点 </b><b>$2P$</b>：直线改成 $P$ 处的切线。$P$ 算两个重合交点，再取真正的第三个交点 $R'$。$R'$ 必须同时在切线和曲线上，$2P$ 是 $R'$ 的反射。

![Lecture 5 figure 2](figures/lecture-05-figure-02.png)

实数曲线示意。切线在 $P=(1,2)$ 相切，第三个交点是 $R'=(-31/16,175/64)$，反射后得到 $2P=(-31/16,-175/64)$。

想检查图上的交点，可以把切线 $y=(9-x)/4$ 代回 $y^2=x^3-4x+7$。整理得 $(x-1)^2(16x+31)=0$。$x=1$ 是重根，对应切点 $P$，$x=-31/16$ 对应 $R'$。

<b>补充 · 点加和倍点的计算公式（课件 p. 11）</b>

对 $P=(x_1,y_1)$、$Q=(x_2,y_2)$，所有坐标计算都模 $p$。分数用「分子乘分母的模逆元」计算。

| 情况 | 斜率 $\lambda$ |
| --- | --- |
| 点加，$x_1\ne x_2$ | $(y_2-y_1)(x_2-x_1)^{-1}\bmod p$ |
| 倍点，$P=Q$ 且 $y_1\ne0$ | $(3x_1^2+a)(2y_1)^{-1}\bmod p$ |

$$
x_3=(\lambda^2-x_1-x_2)\bmod p,\qquad
y_3=(\lambda(x_1-x_3)-y_1)\bmod p.
$$

这里的 $y_3$ 已完成反射。要单独找第三个交点，先取同一个 $x_3$，再代入直线 $y_{R'}=y_1+\lambda(x_3-x_1)\pmod p$。若 $Q=-P$，则 $P+Q=\mathcal O$（无穷远点）。若倍点时 $y_1=0$，同样得到 $\mathcal O$。 [SEC 1 · Elliptic Curves over a Prime Field](https://www.secg.org/sec1-v2.pdf#page=13)

<b>补充 · 课件例题 · 求 2P（p. 11）</b>

题设 $y^2\equiv x^3+2x+2\pmod{17}$，$P=(5,1)$。代入检查，$5^3+2\cdot5+2=137\equiv1=1^2\pmod{17}$。

1. <b>求逆元</b>：分母 $2y_1=2$。$17=8\cdot2+1$，所以 $1=17-8\cdot2$，得 $2^{-1}\equiv-8\equiv9\pmod{17}$。
2. <b>算斜率</b>：分子 $3\cdot5^2+2=77\equiv9$。$\lambda=9\cdot9\bmod17=81\bmod17=13$。
3. <b>算横坐标</b>：$x_3=(13^2-5-5)\bmod17=159\bmod17=6$。
4. <b>算第三个交点再反射</b>：代回切线得 $y_{R'}=1+13(6-5)=14$，所以 $R'=(6,14)$。取负得到 $-14\equiv3\pmod{17}$，所以 <b>$2P=(6,3)$</b>。
5. <b>检查在曲线上</b>：$3^2=9$，而 $6^3+2\cdot6+2=230\equiv9\pmod{17}$。

<b>补充 · 标量乘法和 ECDLP 小例子（课件 p. 10）</b>

令 $G=(5,1)$，用同一条模 17 的曲线。已知 $2G=(6,3)$。求 $3G=G+2G$ 时，斜率是 $(3-1)(6-5)^{-1}=2$，所以 $x_3=2^2-5-6\equiv10$，$y_3=2(5-10)-1\equiv6\pmod{17}$，得 $3G=(10,6)$。若题目反过来给目标 $P=(10,6)$，在小参数下逐次算 $G,2G,3G$，到第三步命中，所以 $k=3$。

算较大的倍数可用 <b>double-and-add</b>。例如 $5G=4G+G$。先倍点 $2G$：$6^{-1}\equiv3$，$\lambda=(3\cdot6^2+2)3\equiv7$，所以 $4G=(3,1)$。再加 $G=(5,1)$，斜率为 $0$，因此 $5G=(-8,-1)\bmod17=(9,16)$。

### SET architecture

<b><u>What is SET?</u></b>

SET is an open encryption and security specification designed to protect credit card transactions over the internet.

<b>Three SET services</b>

- <b>Secure communication</b> → provides a secure communication channel among transaction participants
- <b>Trust</b> → provides trust through X.509v3 digital certificates
- <b>Privacy</b> → makes information available only to the necessary parties

<b>Seven SET requirements</b>

1. Confidentiality of payment and ordering information
2. Integrity of all transmitted data
3. Authentication of legitimate cardholders
4. Authentication of legitimate merchants
5. Use of best security practices and system design techniques
6. Independence from transport security mechanisms
7. Interoperability among software and network providers

<b>Three main functionalities（按课件 p. 17 的历史 SET 设计）</b>

- <b>Authentication</b> → X.509v3 digital certificates
- <b>Message confidentiality</b> → encryption (typically DES)
- <b>Message integrity</b> → RSA digital signatures with SHA-1

<b>Six participants</b>

- <b>Cardholder</b> → purchases goods or services
- <b>Issuer</b> → cardholder’s bank
- <b>Merchant</b> → provides goods or services
- <b>Acquirer</b> → merchant’s bank
- <b>Payment gateway</b> → processes payment requests
- <b>Certificate authority</b> → issues and manages digital certificates

### Dual signature

<b><u>What is the purpose of dual signature in SET?</u></b>

A dual signature links order information and payment information while preventing the merchant and the bank from accessing each other’s sensitive information.

<b>Dual signature generation</b>

![Lecture 5 figure 3](figures/lecture-05-figure-03.png)

<b>补充 · 生成双重签名（课件 pp. 21–24、40）</b>

<b>OI</b> 是给商家看的订单信息，<b>PI</b> 是给支付网关处理的付款信息。<b>Digest</b> 是哈希运算得到的消息摘要。$\parallel$ 表示按顺序拼接。

1. 分别算 $\mathrm{OIMD}=H(\mathrm{OI})$ 和 $\mathrm{PIMD}=H(\mathrm{PI})$。
2. 按课件 pp. 23–24、40 的顺序，把 OIMD 放左边、PIMD 放右边，再算 $\mathrm{POMD}=H(\mathrm{OIMD}\parallel\mathrm{PIMD})$。
3. 持卡人用自己的<b>签名私钥</b>对 POMD 签名，得到同一个 DS。商家用 OI 和 PIMD 重建 POMD，支付网关用 OIMD 和 PI 重建 POMD。两边都用持卡人的<b>签名公钥</b>验 DS。

<b>课件勘误（pp. 23、25）</b> · p. 23 的说明句把 OI、PI 的收件方对调了。p. 25 的情景图写了两种拼接顺序，还让商家对 PI 密文重新哈希。复习时用 pp. 23–24、40 的公式，验签双方保持同一个拼接顺序，商家使用持卡人提供的 <b>PIMD，也就是 PI 原文的摘要</b>。 [SET Business Description · Dual Signature](https://www.maithean.com/docs/set_bk1.pdf#page=31)

<b>Merchant verification</b>

![Lecture 5 figure 4](figures/lecture-05-figure-04.png)

<b>补充 · 商家怎么验（课件 p. 24）</b>

1. 商家用拿到的 <b>OI 原文</b>自己算 $H(\mathrm{OI})$。
2. 把这个结果放在左边，把收到的 <b>PIMD</b> 放在右边，算 $H(H(\mathrm{OI})\parallel\mathrm{PIMD})$。
3. 从已验证的持卡人签名证书取公钥，用重建的摘要验证 DS。支付信息 PI 通过商家转交网关，商家可以转发其密文。

<b>Bank verification（payment gateway side）</b>

![Lecture 5 figure 5](figures/lecture-05-figure-05.png)

<b>补充 · 支付网关怎么验（课件 pp. 24、41–42）</b>

1. 网关解开数字信封取得会话密钥，再解密得到 <b>PI 原文</b>，自己算 $H(\mathrm{PI})$。
2. 把收到的 <b>OIMD</b> 放在左边，把自己算出的 $H(\mathrm{PI})$ 放在右边，算 $H(\mathrm{OIMD}\parallel H(\mathrm{PI}))$。
3. 用同一持卡人公钥和重建的摘要验证 DS。网关还检查授权请求和 PI 的交易编号是否一致。

<b>补充 · 数值练习 · 拼接和哈希怎么做</b>

按课件的历史算法用 SHA-1 演示。设 OI 为 ASCII 文本 `Book x1`，PI 为 `HKD 20`。

| 输入 | SHA-1 摘要（十六进制显示） |
| --- | --- |
| OI 原文 | 89d03b4c21c7235ea6dd4778d16a50b0048f47ca |
| PI 原文 | 7b95053f856bd854e614616991e328c6f7f56c61 |
| OIMD 的 20 bytes，接 PIMD 的 20 bytes | dcb3d3958dac50b51fd5b8d51d570c0e4d0aaa67 |

实际拼接的是两个摘要的原始 bytes，共 40 bytes。表中的 40 个十六进制字符只是每个摘要的显示形式。商家自行算出第一行、收到第二行。网关收到第一行、自行算出第二行。两边按同样的顺序都得到第三行，用它验 DS。交换拼接顺序后，联合摘要会变成 2c458f6bd70c7b8d38d99cefc27223c742af29fa。

### Digital certificates in SET

<b><u>What is a digital certificate?</u></b>

A digital certificate is an electronic document digitally signed by a certificate authority that binds an entity’s identity to its public key.

<b>Certificate authority (CA)</b>

A certificate authority is a trusted third party that authenticates identities and issues digitally signed certificates binding identities to public keys.

<b>补充 · 证书和签名分别验证什么（课件 pp. 27–28）</b>

先用可信 CA 的公钥验<b>证书里的 CA 签名</b>，确认持卡人的身份和公钥绑定。再用证书里取出的<b>持卡人签名公钥</b>来验消息签名或 DS。这里用到两把不同的公钥。

<b>Three basic services of a CA</b>

- <b>Certificate issuance</b> → 签发证书，建立身份与公钥的绑定。
- <b>Certificate renewal</b> → 续期，签发后续有效的证书。
- <b>Certificate revocation</b> → 吊销，例如私钥泄露后让证书在到期前失效。CRL 是证书吊销列表。

<b>Three components of an X.509v3 certificate（课件 p. 14）</b>

| 组成 | 内容 |
| --- | --- |
| tbsCertificate | CA 要签的正文，含证书序列号、颁发者、有效期、主体身份、主体公钥及扩展 |
| signatureAlgorithm | 说明 CA 用哪个算法签了这份证书 |
| signatureValue | CA 对编码后的 tbsCertificate 产生的签名值 |

验证证书时，要检查 CA 签名、信任链、有效期和适用的吊销状态。 [RFC 5280 · Certificate Fields](https://www.rfc-editor.org/rfc/rfc5280.html#section-4.1.1)

<b>Two certificates in SET</b>

- <b>Signature certificate</b> → 公钥用于验证该实体的签名。
- <b>Key exchange certificate</b> → 公钥用于保护发给该实体的会话密钥。

<b>Cardholder registration</b>

![Lecture 5 figure 6](figures/lecture-05-figure-06.png)

<b>补充 · 持卡人注册的三组消息（课件 pp. 30–35）</b>

| 消息 | 方向 | 用途 |
| --- | --- | --- |
| CardCInitReq / CardCInitRes | 持卡人 → CCA / CCA → 持卡人 | 请求开始注册。CCA 签发响应并带回原请求的标识和 challenge，提供后续加密所需的 CCA 证书信息。 |
| RegFormReq / RegFormRes | 持卡人 → CCA / CCA → 持卡人 | 持卡人用 CCA 证书对应的公钥保护敏感付款卡数据。CCA 返回对应的注册表单或表单响应。 |
| CertReq / CertRes | 持卡人 → CCA / CCA → 持卡人 | 持卡人提交填写后的注册信息和公钥。CCA 跟发卡行核验后签发证书，再经 CertRes 发回。 |

CCA 是 <b>Cardholder CA</b>。商家注册时对应 <b>MCA（Merchant CA）</b>。商家的收单行或支付品牌先核验申请，再由 MCA 签发证书（课件 pp. 36–37）。

### SET purchase transaction

<b>Six-step transaction flow</b>

![Lecture 5 figure 7](figures/lecture-05-figure-07.png)

<b>补充 · 六条购买消息 · 方向与作用（课件 pp. 39–46）</b>

| 顺序 | 消息 | 方向 | 作用 |
| --- | --- | --- | --- |
| 1 | PReq · Purchase Request | 持卡人 → 商家 | 确认订单，附双重签名与供网关处理的加密 PI。 |
| 2 | AuthReq · Authorization Request | 商家 → 支付网关 | 转交加密 PI 并请求授权。网关校验交易，然后向发卡行请求决定。 |
| 3 | AuthRes · Authorization Response | 支付网关 → 商家 | 返回发卡行批准或拒绝的结果。批准时可带与交易对应的 capture token。 |
| 4 | PRes · Purchase Response | 商家 → 持卡人 | 通知购买结果。 |
| 5 | CapReq · Capture Request | 商家 → 支付网关 | 提交金额、交易号及授权引用或 capture token，请求收取已授权款项。 |
| 6 | CapRes · Capture Response | 支付网关 → 商家 | 返回收款处理结果与实际捕获金额。 |

<b><u>What is the difference between payment authorization and payment capture?</u></b>

Payment authorization checks whether a payment can be approved, while payment capture requests the collection of previously authorized funds.

<b>补充 · 记住 authorization、capture 和 settlement</b>

授权先取得发卡行同意。捕获由商家发起，要求收取已授权的金额。后续结算处理资金划拨，商家的收单行参与到账。记消息顺序时抓住这三对：<b>PReq / PRes、AuthReq / AuthRes、CapReq / CapRes</b>。购买流程里 PReq 先发，PRes 在 AuthRes 之后返回。

<b>补充 · 课件的 SET 开销（p. 50）</b>

课件的简单购买统计给出 4 条商家–持卡人消息与 2 条商家–网关消息，总计 $4+2=6$，另有 6 次签名、9 个 RSA 加解密周期、4 个 DES 加解密周期和 4 次证书验证。上面的六步表按 pp. 39–46 的购买、授权和捕获流程来记。

<b>Four SET security features</b>

- <b>Layered cryptography</b> → combines RSA and symmetric encryption
- <b>Separation of duties</b> → merchants ordinarily receive OI and forward encrypted PI; the payment side receives PI and the OI digest
- <b>Strong identity binding</b> → certificates bind identities to public keys
- <b>Message integrity</b> → digital signatures protect critical messages against modifications

<b><u>Why does SET use hybrid encryption?</u></b>

SET uses symmetric encryption for efficient data encryption and asymmetric encryption for secure session-key transport, combining confidentiality with computational efficiency.

<b>补充 · 数字信封里的两层加密（课件 pp. 41–42、47–48）</b>

1. 持卡人生成会话密钥 $K$，用 $K$ 加密需要保密的 PI。
2. 用<b>支付网关的密钥交换公钥</b>保护 $K$，将数字信封和密文经商家转交。
3. 网关用自己的密钥交换私钥恢复 $K$，再用 $K$ 解出 PI。持卡人的签名公钥用于另外的双重签名验证。 [SET Business Description · Purchase Request](https://www.maithean.com/docs/set_bk1.pdf#page=66)

<b>Three reasons for SET failure</b>

- <b>Less benefits than expected</b> → merchants may still obtain credit card numbers from acquirers, weakening the security benefits
- <b>Too high costs</b> → SET requires expensive public key infrastructure
- <b>No advantages for customers</b> → customers need special software and certificates, and may face less favorable transaction reversal arrangements

---
