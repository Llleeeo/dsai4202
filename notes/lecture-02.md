# Lecture 2 · Number Theory

### Divisibility and GCD

<b>Divisibility</b> → $b\mid a$ means $a=mb$ for some integer $m$.

<b>Prime number</b> → a positive integer with exactly two positive divisors, 1 and itself.

<b>Composite number</b> → a positive integer with more than two positive divisors.

<b>GCD (greatest common divisor)</b> → the largest positive integer that divides both integers.

<b>Relatively prime</b> → two integers $a,b$ such that $\gcd(a,b)=1$.

<b>Euclidean algorithm</b> → $\gcd(a,b)=\gcd(b,a\bmod b)$.

<b>补充 · 欧几里得算法怎么停（课件 pp. 12–14）</b>

每一步把「除数、余数」作为下一组数。余数变成 $0$ 时，最后一次除法的除数就是 GCD。

$$
\gcd(48,18)=\gcd(18,12)=\gcd(12,6)=\gcd(6,0)=6
$$

### Modular arithmetic

$$
a\bmod n=r
$$

$n$ → <b>modulus</b> · $r$ → <b>remainder</b>

<b>补充 · 模数和余数（课件 p. 18）</b>

在 $a=qn+r$ 里，$q$ 是商、$n$ 是模数、$r$ 是余数。对正模数 $n$，标准余数满足 $0\le r<n$。

例如 $-11=(-2)\times7+3$，所以 $-11\bmod7=3$。

<b><u>Congruence</u></b>

<b>补充 · 怎么判断同余（课件 p. 19）</b>

两个数除以同一个模数，余数相同。做题时直接看两数的差是否为模数的倍数。

$$
a\equiv b\pmod n\quad\Longleftrightarrow\quad a\bmod n=b\bmod n\quad\Longleftrightarrow\quad n\mid(a-b)
$$

例如 $73\equiv4\pmod{23}$，因为 $73-4=69=3\times23$。

![Lecture 2 figure 1](figures/lecture-02-figure-01.png)

<b>消去律就是：同余式两边乘了同一个数，如果这个数和模数互质，就能把它划掉。</b>

<b>补充 · 消去律怎么用（课件 p. 19）</b>

$$
ux\equiv uy\pmod n,\quad\gcd(u,n)=1\quad\Longrightarrow\quad x\equiv y\pmod n
$$

先算<b>要消去的数与模数的 GCD</b>。例如 $2\times6\equiv2\times1\pmod5$，因为 $\gcd(2,5)=1$，可以消去 $2$。模 $6$ 时，$2\times4\equiv2\times1$，但 $4$ 和 $1$ 相差 $3$，所以直接消去会出错。

### Inverses and Bézout’s identity

<b>Additive inverse</b>

<b>补充 · 加法逆元（课件 p. 24）</b>

加上一个数，结果取模后等于 $0$，这个数就是加法逆元。例如模 $7$ 时，$3+4\equiv0\pmod7$，所以 $4$ 是 $3$ 的加法逆元。

<b><u>Multiplicative inverse (modular inverse)</u></b>

The modular inverse of $a$ modulo $m$ is an integer $x$ such that $ax\equiv1\pmod m$. <b><u>It exists if and only if </u></b><b><u>$\gcd(a,m)=1$</u></b><b><u>.</u></b>

<b>补充 · 乘法逆元怎么用（课件 p. 25）</b>

乘上逆元，效果等于撤销原来的乘法。模 $7$ 时，$3\times5\equiv1$，所以 $3$ 的逆元是 $5$。解 $3x\equiv4\pmod7$ 时，两边乘 $5$，得到 $x\equiv20\equiv6\pmod7$。

![Lecture 2 figure 2](figures/lecture-02-figure-02.png)

<b>Bézout’s identity</b>

<b>补充 · 用贝祖等式找逆元（课件 pp. 28–33）</b>

$$
ax+by=\gcd(a,b)
$$

把 $b$ 设为模数。如果右边等于 $1$，对 $b$ 取模后只剩 $ax\equiv1\pmod b$，所以 $a$ 前面的系数 $x$ 就是逆元。例如 $3(-2)+7(1)=1$，所以 $3$ 在模 $7$ 下的逆元是 $-2\bmod7=5$。

![Lecture 2 figure 3](figures/lecture-02-figure-03.png)

<b><u>The significance of modular inverses in number theory and cryptography</u></b>

<b><u>Modular inverses enable division and the solving of congruences</u></b> in modular arithmetic. In RSA, the private key exponent $d$ is calculated as the modular inverse of the public key exponent $e$ modulo $\varphi(n)$.

### Fermat’s little theorem

$p$ is prime and $\gcd(a,p)=1$.

![Lecture 2 figure 4](figures/lecture-02-figure-04.png)

![Lecture 2 figure 5](figures/lecture-02-figure-05.png)

<b>补充 · 费马小定理的使用条件（课件 p. 37）</b>

- 用 $a^{p-1}\equiv1\pmod p$ 缩减指数时，先确认 <b><u>$p$</u></b><b><u> 是质数，且 </u></b><b><u>$\gcd(a,p)=1$</u></b>。两条都满足时，可以把指数按 $p-1$ 取余。
- 模 $20$ 时，虽然 $\gcd(3,20)=1$，但 $20$ 是合数。算 $3^{103}\bmod20$ 时可以用欧拉定理，按 $\varphi(20)$ 缩减指数。
- 另一种写法 $a^p\equiv a\pmod p$ 在 $p$ 为质数时对任意整数 $a$ 成立。

### Euler’s totient function and Euler’s theorem

<b><u>Define Euler’s totient function</u></b>

Euler’s totient function <b><u>counts the number of positive integers less than </u></b><b><u>$n$</u></b><b><u> that are relatively prime to </u></b><b><u>$n$</u></b>, for $n>1$.

<b>欧拉函数 </b><b>$\varphi(n)$</b><b> 就是在数：从 </b><b>$1$</b><b> 到 </b><b>$n-1$</b><b>，有多少个数和 </b><b>$n$</b><b> 的最大公因数是 </b><b>$1$</b><b>。</b>

![Lecture 2 figure 6](figures/lecture-02-figure-06.png)

<b>General cases</b> · 直接用

<b>补充 · 欧拉函数三种常用公式（课件 pp. 40–42）</b>

| $n$ 的形式 | 怎么算 $\varphi(n)$ | 例子 |
| --- | --- | --- |
| 质数 $p$ | $\varphi(p)=p-1$ | $\varphi(7)=6$ |
| 质数的幂 $p^k$ | $\varphi(p^k)=p^k-p^{k-1}$ | $\varphi(8)=8-4=4$ |
| 两个不同的质数相乘 $pq$ | $\varphi(pq)=(p-1)(q-1)$ | $\varphi(10)=(2-1)(5-1)=4$ |

若 $\gcd(a,b)=1$，可以拆成 $\varphi(ab)=\varphi(a)\varphi(b)$，所以下面的例题把 $20$ 拆成 $4\times5$。

![Lecture 2 figure 7](figures/lecture-02-figure-07.png)

<b>补充 · 用欧拉定理算大指数</b>

欧拉定理（课件 p. 43）给出 $a^{\varphi(n)}\equiv1\pmod n$，条件是 $\gcd(a,n)=1$。下面用它来算 $3^{103}\bmod20$。

1. 检查互质。$\gcd(3,20)=1$。
2. 算 $\varphi(20)$。$20=4\times5$，所以 $\varphi(20)=\varphi(4)\varphi(5)=2\times4=8$，因此 $3^8\equiv1\pmod{20}$。
3. 拆开指数。$103=12\times8+7$，所以 $3^{103}=(3^8)^{12}\cdot3^7\equiv3^7\pmod{20}$。
4. 算最后的余数。$3^7=2187$，所以 $3^{103}\bmod20=7$。

### Chinese Remainder Theorem

<b><u>State the Chinese Remainder Theorem (CRT).</u></b>

The Chinese Remainder Theorem states that a system of congruences with <b><u>pairwise coprime moduli</u></b> has a <b><u>unique solution modulo the product of the moduli</u></b>.

<b><u>How is CRT used in cryptography?</u></b>

CRT is used to optimize RSA operations by decomposing large modular computations into smaller modular computations and combining their results.

<b>补充 · CRT 两种解法（课件 pp. 48–53）</b>

题目给出 $x\equiv2\pmod3$、$x\equiv3\pmod5$、$x\equiv2\pmod7$。

- <b>代入法（Substitution Method）</b> 先写 $x=2+3k$，代入模 $5$ 的条件得 $k\equiv2\pmod5$，所以 $x=8+15t$。再代入模 $7$ 的条件得 $t\equiv1\pmod7$，所以 $x\equiv23\pmod{105}$。
- <b>公式法（Formula Method）</b> 先求 $M=105$。把各模数从乘积中除掉得到 $M_i=M/m_i$，再求 $y_i$ 使 $M_i y_i\equiv1\pmod{m_i}$。最后算 $x=(\sum_i a_i M_i y_i)\bmod M$。本题是 $(2\times70+3\times21+2\times15)\bmod105=23$。

公式法里，$M_i y_i$ 在自己的模数下余 $1$，在其他模数下余 $0$，所以每一项只留下本行要求的余数 $a_i$。

<b>补充 · CRT 公式法计算表</b>

| 模数 $m_i$ | 目标余数 $a_i$ | $M_i=105/m_i$ | 逆元 $y_i$ | 本项 $a_i M_i y_i$ |
| --- | --- | --- | --- | --- |
| 3 | 2 | 35 | 2 | 140 |
| 5 | 3 | 21 | 1 | 63 |
| 7 | 2 | 15 | 1 | 30 |

以第一行为例，$35\bmod3=2$，而 $2\times2\bmod3=1$，因此第一行的逆元是 $2$，另外两行的逆元是 $1$。最后 $(140+63+30)\bmod105=23$。

---
