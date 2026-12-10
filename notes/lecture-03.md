# Lecture 3 · Cryptography

### Basic terms and security requirements

- <b>Cryptography</b> → designing cryptographic algorithms and protocols
- <b>Cryptanalysis</b> → breaking cryptographic algorithms and protocols
- <b>Cryptology</b> → the study of both cryptography and cryptanalysis

<b><u>What are the four security requirements?</u></b>

- <b>Authentication</b> → verify the identities of the sender and receiver
- <b>Privacy (confidentiality)</b> → only the sender and intended receiver know the message content
- <b>Integrity</b> → ensure that the message has not been modified
- <b>Non-repudiation</b> → the sender cannot deny having sent the message

### Symmetric encryption

Symmetric encryption uses a <b><u>single shared secret key</u></b> for both encryption and decryption.

<b>Advantages</b>

- faster than asymmetric encryption
- requires less computational power
- ideal for encrypting large amounts of data

<b>Disadvantages</b>

- difficult key distribution
- does not support digital signatures or non-repudiation by itself

### Asymmetric encryption

Asymmetric encryption uses a pair of mathematically related keys, a <b><u>public key for encryption</u></b> and a <b><u>private key for decryption</u></b>.

<b><u>What two problems does public-key cryptography address?</u></b>

- <b>Key distribution</b>
- <b>Digital signatures</b>

<b>补充 · 加密和签名分别用谁的钥匙（课件 pp. 52–56）</b>

| 用途 | 发送方 | 接收方 |
| --- | --- | --- |
| 加密 / 解密 | 用接收方公钥加密 | 用接收方私钥解密 |
| 签名 / 验签 | 用发送方私钥签名 | 用发送方公钥验签 |

### Caesar cipher

<b><u>Why is the Caesar cipher insecure?</u></b>

It has only <b><u>25 non-trivial possible keys</u></b> and can be easily broken by brute force.

<b>补充 · 移位公式（课件 pp. 16–18）</b>

把 A–Z 编成 0–25。加密加上移位量 $k$，解密减去 $k$，两次都对 $26$ 取模。

$$
C=(M+k)\bmod26,\qquad M=(C-k)\bmod26
$$

### One-time pad (OTP)

<b>Key requirements</b>

- the key must be <b>uniformly random</b>
- the key must be at least as long as the plaintext
- the key must <b>never be reused</b>
- the key must be kept secret

<b><u>Why does the one-time pad provide perfect secrecy?</u></b>

For messages of the same length, the ciphertext <b><u>reveals no information about the plaintext</u></b> when the key is uniformly random, secret and used only once. For each possible plaintext, exactly one key maps it to the observed ciphertext, and all those keys are equally likely. [Boneh & Shoup · Perfect secrecy](https://crypto.stanford.edu/dabo/cryptobook/BonehShoup_0_5.pdf#page=23)

<b>Binary one-time pad</b> uses exclusive OR (XOR).

<b>补充 · 二进制 OTP 怎么算（课件 pp. 24–25）</b>

加密 $C=M\oplus K$，解密 $M=C\oplus K$。同一把密钥 XOR 两次会抵消。课件例子中，`11011011` XOR `01101001` 得到 `10110010`。

<b><u>Why is the one-time pad not widely used?</u></b>

- difficulty in generating large quantities of random keys
- <b>mammoth key distribution problem</b> → both parties need a fresh key as long as each message

### RSA algorithm

1. <b>Stage 1 · Key generation</b> → Choose distinct primes $p,q$. Compute $n=pq$ and $\varphi(n)=(p-1)(q-1)$. Choose $e$ with $1<e<\varphi(n)$ and $\gcd(e,\varphi(n))=1$. Use the extended Euclidean algorithm to find $d$ such that $ed\equiv1\pmod{\varphi(n)}$. Public key $(e,n)$, private key $(d,n)$.
2. <b>Stage 2 · Encryption</b> → $C=M^e\bmod n$, where $0\le M<n$.
3. <b>Stage 3 · Decryption</b> → $M=C^d\bmod n$.

<b>补充 · 课件例题与勘误（pp. 34–35）</b>

取 $p=5,q=7$，得 $n=35$、$\varphi(n)=24$。$e=5$ 时，最小正逆元是 $d=5$。课件用的 $d=29$ 也成立，因为 $29\equiv5\pmod{24}$。

$12^5$ 可以拆成 $12^2\cdot12^3$。两项先取模，得 $12^5\equiv4\cdot13\equiv17\pmod{35}$。

<b>第 35 页的解密表有两处余数错误。</b> $17^{29}\bmod35=12$（L），$10^{29}\bmod35=5$（E）。完整的还原序列是 $12,15,22,5$（LOVE）。

![Lecture 3 figure 1](figures/lecture-03-figure-01.png)

![Lecture 3 figure 2](figures/lecture-03-figure-02.png)

<b>补充 · 为什么解密会还原明文</b>

1. $C=M^e\bmod n$ 表示 $C$ 是 $M^e$ 除以 $n$ 的余数，两者同余，所以 $C^d\equiv M^{ed}\pmod n$。
2. $ed\equiv1\pmod{\varphi(n)}$ 表示 $ed=1+k\varphi(n)$，所以 $M^{ed}=M\cdot(M^{\varphi(n)})^k$。
3. 若 $\gcd(M,n)=1$，欧拉定理给出 $M^{\varphi(n)}\equiv1\pmod n$。括号换成 $1$ 后，得到 $C^d\equiv M\pmod n$。若 $M$ 与 $n$ 不互质，可以分别对 $p,q$ 验证同余，再用 Lecture 2 的 CRT 合并。

<b><u>What is the mathematical foundation of RSA security?</u></b>

RSA security relies on the <b><u>computational difficulty of factoring a large composite modulus into its original prime factors</u></b>.

<b>补充 · 为什么分解出质因数就能算私钥（课件 pp. 59–63）</b>

知道 $p,q$ 后，就能算 $\varphi(n)$，再用公开的 $e$ 求逆元 $d$。知道 $d$ 就能把 $M\mapsto M^e\bmod n$ 逆转，所以 $d$ 是这个单向函数的<b>陷门（trapdoor）</b>。

### Diffie–Hellman key agreement

<b><u>What is the Diffie–Hellman algorithm?</u></b>

It allows two parties to <b><u>establish a shared secret over a public channel</u></b> without transmitting the actual secret.

<b>补充 · 两边为什么算出同一个值（课件 pp. 45–48）</b>

$p,g$ 公开，$a,b$ 各自保密。Alice 和 Bob 交换 $A=g^a\bmod p$ 和 $B=g^b\bmod p$，再用自己的私密指数对对方的公开值做幂运算。

$$
B^a\equiv(g^b)^a=g^{ab}=(g^a)^b\equiv A^b\pmod p
$$

课件第 48 页例题中，$p=23$、$g=9$、$a=4$、$b=3$。公开值是 $A=6$、$B=16$，两边都算出共享值 $9$。

Its security is related to the difficulty of the <b>discrete logarithm problem</b>. Given $g,p$ and $g^a\bmod p$, it is computationally difficult to recover $a$ for suitable parameters.

<b>补充 · 离散对数在问什么</b>

知道指数 $3$，很容易算出 $2^3\bmod5=3$。反过来，给定 $2^x\equiv3\pmod5$，要求找一个满足条件的指数 $x$，这就是离散对数问题。

<b><u>How can we prevent man-in-the-middle (MITM) attacks?</u></b>

Unauthenticated Diffie–Hellman is vulnerable to MITM attacks. <b><u>Authenticate the peer and its key exchange.</u></b> [IETF · RFC 5246, Appendix F.1.1.1](https://datatracker.ietf.org/doc/html/rfc5246#appendix-F.1.1.1)

- digital certificates issued by trusted CAs
- public key infrastructure (PKI)
- authenticated TLS [IETF · TLS 1.3, RFC 9846](https://datatracker.ietf.org/doc/html/rfc9846#section-1)

---
