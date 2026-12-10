# Lecture 4 · Digital Signature

### AES

The Advanced Encryption Standard is a symmetric block cipher with a fixed block size of 128 bits and key lengths of 128, 192 or 256 bits.

<b>补充 · 轮数与密钥长度（课件 pp. 5、19、26）</b>

密钥每 32 位算一个 word。AES-128、AES-192、AES-256 分别有 4、6、8 个密钥 words，加 6 得到 <b>10、12、14 轮</b>。Round 0 先做 AddRoundKey。正式轮数从 Round 1 起算，最后一轮省略 MixColumns。 [NIST FIPS 197 · §5](https://csrc.nist.gov/files/pubs/fips/197/final/docs/fips-197.pdf#page=18)

Four operations of AES:

SubBytes → substitute each byte using an S-box → non-linear transformation

ShiftRows → cyclically shift rows to the left → diffusion

MixColumns → mix each column using matrix multiplication in GF$(2^8)$ → diffusion

AddRoundKey → XOR the state with the round key → key mixing

Final round without MixColumns

![Lecture 4 figure 1](figures/lecture-04-figure-01.png)

<b>补充 · AES 的有限域算术（课件 pp. 7–10）</b>

每个 byte 的 8 个 bit 是多项式的系数，最高位对应 $x^7$。例如十六进制 B 是十进制 11，写成 4 bits 是 1011，所以 0x1B 写成 00011011。AES 的 GF$(2^8)$ 乘法用多项式 $x^8+x^4+x^3+x+1$（0x11B）约减，域内加减都是 XOR。

- <b>加法</b>：0x53 XOR 0xCA，就是 01010011 XOR 11001010，得 10011001 = 0x99。
- <b>乘以 0x01</b>：原值不变，所以 $01\cdot46=46$、$01\cdot\mathrm{A6}=\mathrm{A6}$。此处和下面的 byte 都用十六进制。
- <b>乘以 0x02</b>：左移一位并保留低 8 bits。原最高位为 1 时，再 XOR 0x1B。0x87 是 10000111，左移后低 8 位是 00001110，再 XOR 00011011 得 00010101 = <b>0x15</b>。多项式写法为 $x(x^7+x^2+x+1)=x^8+x^3+x^2+x$，与 $x^8+x^4+x^3+x+1$ 做 XOR 后剩 $x^4+x^2+1$。
- <b>乘以 0x03</b>：先乘 0x02，再 XOR 原 byte。0x6E 的最高位是 0，左移得 0xDC，所以 $03\cdot\mathrm{6E}=\mathrm{DC}\oplus\mathrm{6E}=\mathrm{B2}$。

<b>课件勘误（pp. 7、9、14）</b> · $02\cdot87$ 的结果是 <b>15</b>。p. 14 计算左上角时，把这个 15 直接放进 XOR 式即可。p. 7 的 GF(8) 是由二进制多项式构成的有限域，整数模 8 的算术无法让 2 等非零元素求乘法逆元。

<b>补充 · SubBytes 查表（课件 pp. 11–12）</b>

十六进制 byte 的左半字节决定行号，右半字节决定列号。例如 95 查第 9 行第 5 列得 2A，EA 查第 E 行第 A 列得 87。p. 12 的四行逐字节替换如下。

```txt
EA 04 65 85 → 87 F2 4D 97
83 45 5D 96 → EC 6E 4C 90
5C 33 98 B0 → 4A C3 46 E7
F0 2D AD C5 → 8C D8 95 A6
```

<b>ShiftRows</b>

The rule is fixed. 第 1、2、3、4 行分别循环左移 0、1、2、3 bytes。移出去的 byte 从右边补回。

<b>MixColumns</b>

用固定矩阵乘状态的每一列。每个输出 byte 的算法是「取系数矩阵的一行，和输入列逐项相乘，再 XOR 四个积」。对每列用下面四行系数。

```txt
02 03 01 01
01 02 03 01
01 01 02 03
03 01 01 02
```

<b>补充 · MixColumns 四列计算（课件 pp. 14–15）</b>

第一列是 87 6E 46 A6。第一行的四个积是 15、B2、46、A6，依次 XOR 得 A7、E1、47。下面每组的四个算式按输出列从上到下排列。

```txt
87 6E 46 A6 → 47 37 94 ED
  (15⊕B2⊕46⊕A6=47)  (87⊕DC⊕CA⊕A6=37)
  (87⊕6E⊕8C⊕F1=94)  (92⊕6E⊕46⊕57=ED)

F2 4C E7 8C → 40 D4 E4 A5
  (FF⊕D4⊕E7⊕8C=40)  (F2⊕98⊕32⊕8C=D4)
  (F2⊕4C⊕D5⊕8F=E4)  (0D⊕4C⊕E7⊕03=A5)

4D 90 4A D8 → A3 70 3A A6
  (9A⊕AB⊕4A⊕D8=A3)  (4D⊕3B⊕DE⊕D8=70)
  (4D⊕90⊕94⊕73=3A)  (D7⊕90⊕4A⊕AB=A6)

97 EC C3 95 → 4C 9F 42 BC
  (35⊕2F⊕C3⊕95=4C)  (97⊕C3⊕5E⊕95=9F)
  (97⊕EC⊕9D⊕A4=42)  (A2⊕EC⊕C3⊕31=BC)
```

<b>What is key expansion?</b>

Key expansion generates a set of round keys from the original cipher key.

<b>What is RotWord?</b>

Cyclically rotates the bytes in a word.

<b>What is SubWord?</b>

Substitutes each byte using an S-box.

<b>What is Rcon?</b>

A round constant used in key expansion.

<b>补充 · AES-128 Key Expansion（课件 pp. 17–18、23）</b>

密钥 “Thats my Kung Fu” 按 ASCII 转成十六进制，每 4 bytes 是一个 word。AES-128 每次生成 4 个 words 组成新的轮密钥。

```txt
w[0] = 54 68 61 74    w[1] = 73 20 6D 79
w[2] = 20 4B 75 6E    w[3] = 67 20 46 75
```

1. RotWord 把 w\[3\] 的首 byte 移到最后，得 20 46 75 67。
2. SubWord 按 S-box 查表，得 B7 5A 9D 85。
3. XOR Rcon\[1\] = 01 00 00 00，得 B6 5A 9D 85。
4. 用以下 4 次 XOR 得到第一轮密钥。比如 w\[4\] 的首 byte 是 54 XOR B6 = E2。

```txt
w[4] = 54 68 61 74 XOR B6 5A 9D 85 = E2 32 FC F1
w[5] = 73 20 6D 79 XOR E2 32 FC F1 = 91 12 91 88
w[6] = 20 4B 75 6E XOR 91 12 91 88 = B1 59 E4 E6
w[7] = 67 20 46 75 XOR B1 59 E4 E6 = D6 79 A2 93
```

继续展开时，AES-128 在 $i$ 为 4 的倍数时使用 RotWord → SubWord → XOR Rcon，其余位置取前一个 word。最后都再 XOR $w[i-4]$。AES-128、192、256 共生成 44、52、60 个 words，分别组成 11、13、15 组轮密钥，含 Round 0。 [NIST FIPS 197 · KeyExpansion](https://csrc.nist.gov/files/pubs/fips/197/final/docs/fips-197.pdf#page=20)

<b>课件勘误（pp. 20、23）</b> · 两页的部分密钥字节与 p. 18 不符。对这道题，用 p. 18 的原始 ASCII 密钥和上面列出的 w\[3\]。这样才能复现课件的轮输出。

<b>补充 · AES Round 0 和 Round 1 全流程（课件 pp. 20–23）</b>

明文 “Two One Nine Two” 与密钥都<b>按列从上到下</b>填入状态。下表每 4 bytes 是一列，从左到右依次是四列。

| 阶段 | 4 列状态（Hex） |
| --- | --- |
| 明文 | 54 77 6F 20 · 4F 6E 65 20 · 4E 69 6E 65 · 20 54 77 6F |
| Round 0 · AddRoundKey | 00 1F 0E 54 · 3C 4E 08 59 · 6E 22 1B 0B · 47 74 31 1A |
| Round 1 · SubBytes | 63 C0 AB 20 · EB 2F 30 CB · 9F 93 AF 2B · A0 92 C7 A2 |
| Round 1 · ShiftRows | 63 2F AF A2 · EB 93 C7 20 · 9F 92 AB CB · A0 C0 30 2B |
| Round 1 · MixColumns | BA 75 F4 7A · 84 A4 8D 32 · E8 8D 06 0E · 1B 40 7D 5D |
| Round 1 · AddRoundKey | 58 47 08 8B · 15 B6 1C BA · 59 D4 E2 E8 · CD 39 DF CE |

1. <b>Round 0</b>：明文与原始密钥逐 byte XOR。第一列是 54 XOR 54 = 00，77 XOR 68 = 1F，6F XOR 61 = 0E，20 XOR 74 = 54。
2. <b>SubBytes</b>：第一列的查表结果是 00 → 63、1F → C0、0E → AB、54 → 20。课件还用 6E 举例，第 6 行第 E 列是 9F。
3. <b>ShiftRows</b>：第二行 C0 2F 93 92 左移 1 格，得 2F 93 92 C0。第三行 AB 30 AF C7 左移 2 格，得 AF C7 AB 30。第四行 20 CB 2B A2 左移 3 格，得 A2 20 CB 2B。第一行不动。
4. <b>MixColumns</b>：用上面的系数矩阵。左上角用 C6 XOR 71 XOR AF XOR A2 得 BA。p. 22 把 11000110 误写成了 CF，正确是 <b>C6</b>。四列的每个输出 byte 如下。

```txt
63 2F AF A2 → BA 75 F4 7A
  (C6⊕71⊕AF⊕A2=BA)  (63⊕5E⊕EA⊕A2=75)
  (63⊕2F⊕45⊕FD=F4)  (A5⊕2F⊕AF⊕5F=7A)

EB 93 C7 20 → 84 A4 8D 32
  (CD⊕AE⊕C7⊕20=84)  (EB⊕3D⊕52⊕20=A4)
  (EB⊕93⊕95⊕60=8D)  (26⊕93⊕C7⊕40=32)

9F 92 AB CB → E8 8D 06 0E
  (25⊕AD⊕AB⊕CB=E8)  (9F⊕3F⊕E6⊕CB=8D)
  (9F⊕92⊕4D⊕46=06)  (BA⊕92⊕AB⊕8D=0E)

A0 C0 30 2B → 1B 40 7D 5D
  (5B⊕5B⊕30⊕2B=1B)  (A0⊕9B⊕50⊕2B=40)
  (A0⊕C0⊕60⊕7D=7D)  (FB⊕C0⊕30⊕56=5D)
```

5. <b>AddRoundKey</b>：把上一步状态与 w\[4\]–w\[7\] 对应 byte XOR。第一列用 BA XOR E2 = 58，75 XOR 32 = 47，F4 XOR FC = 08，7A XOR F1 = 8B。其余三列按表中次序对齐同样计算。

<b>What is the avalanche effect?</b>

A small change in the plaintext or key produces a large change in the ciphertext.

<b>补充 · AES 第二个例题 · 逐轮计算（课件 p. 24）</b>

这题用 AES-128。把课件矩阵按列转回字节序，原明文是 0123456789ABCDEFFEDCBA9876543210，原密钥是 0F1571C947D9E8590CB7ADD6AF7F6798。Round 0 先逐 byte XOR。第一列是 01 XOR 0F = 0E，23 XOR 15 = 36，45 XOR 71 = 34，67 XOR C9 = AE。

Round 1–9 的顺序是 SubBytes → ShiftRows → MixColumns → AddRoundKey。每轮的 AddRoundKey 输出就是下一轮的 Start。Round 10 直接将 ShiftRows 的结果 XOR 轮密钥。比如第一列 4B 85 77 18 XOR B4 8E F3 52 = FF 0B 84 4A。p. 24 的 Round 10 表中有 MixColumns 数值，计算最后密文时跳过这一栏。

<details>
<summary>展开 p. 24 的所有中间值（按列排列）</summary>

```txt
Round 0
Start       01 23 45 67 89 AB CD EF FE DC BA 98 76 54 32 10
Round key   0F 15 71 C9 47 D9 E8 59 0C B7 AD D6 AF 7F 67 98
AddRoundKey 0E 36 34 AE CE 72 25 B6 F2 6B 17 4E D9 2B 55 88

Round 1
Start       0E 36 34 AE CE 72 25 B6 F2 6B 17 4E D9 2B 55 88
SubBytes    AB 05 18 E4 8B 40 3F 4E 89 7F F0 2F 35 F1 FC C4
ShiftRows   AB 40 F0 C4 8B 7F FC E4 89 F1 18 4E 35 05 3F 2F
MixColumns  B9 E4 47 C5 94 8E 20 D6 57 16 9A F5 75 51 3F 3B
Round key   DC 90 37 B0 9B 49 DF E9 97 FE 72 3F 38 81 15 A7
AddRoundKey 65 74 70 75 0F C7 FF 3F C0 E8 E8 CA 4D D0 2A 9C

Round 2
Start       65 74 70 75 0F C7 FF 3F C0 E8 E8 CA 4D D0 2A 9C
SubBytes    4D 92 51 9D 76 C6 16 75 BA 9B 9B 74 E3 70 E5 DE
ShiftRows   4D C6 9B DE 76 9B E5 9D BA 70 51 75 E3 92 16 74
MixColumns  8E B2 DF 2D 22 F2 80 C5 DB DC F7 1E 12 92 C1 52
Round key   D2 C9 6B B7 49 80 B4 5E DE 7E C6 61 E6 FF D3 C6
AddRoundKey 5C 7B B4 9A 6B 72 34 9B 05 A2 31 7F F4 6D 12 94

Round 3
Start       5C 7B B4 9A 6B 72 34 9B 05 A2 31 7F F4 6D 12 94
SubBytes    4A 21 8D B8 7F 40 18 14 6B 3A C7 D2 BF 3C C9 22
ShiftRows   4A 40 C7 22 7F 3A C9 B8 6B 3C 8D 14 BF 21 18 D2
MixColumns  B1 BA F9 1D C1 F3 1F 19 0B 8B 6A 24 CC 07 C3 5C
Round key   C0 AF DF 39 89 2F 6B 67 57 51 AD 06 B1 AE 7E C0
AddRoundKey 71 15 26 24 48 DC 74 7E 5C DA C7 22 7D A9 BD 9C

Round 4
Start       71 15 26 24 48 DC 74 7E 5C DA C7 22 7D A9 BD 9C
SubBytes    A3 59 F7 36 52 86 92 F3 4A 57 C6 93 FF D3 7A DE
ShiftRows   A3 86 C6 DE 52 57 7A 36 4A D3 F7 F3 FF 59 92 93
MixColumns  D4 3B CB 19 11 44 AB B7 FE 06 62 07 0F 73 37 EC
Round key   2C 5C 65 F1 A5 73 0E 96 F2 22 A3 90 43 8C DD 50
AddRoundKey F8 67 AE E8 B4 37 A5 21 0C 24 C1 97 4C FF EA BC

Round 5
Start       F8 67 AE E8 B4 37 A5 21 0C 24 C1 97 4C FF EA BC
SubBytes    41 85 E4 9B 8D 9A 06 FD FE 36 78 88 29 16 87 65
ShiftRows   41 9A 78 65 8D 36 87 9B FE 16 E4 FD 29 85 06 88
MixColumns  2A 83 84 EB 47 E8 18 10 C4 18 27 0A 48 BA 23 F3
Round key   58 9D 36 EB FD EE 38 7D 0F CC 9B ED 4C 40 46 BD
AddRoundKey 72 1E B2 00 BA 06 20 6D CB D4 BC E7 04 FA 65 4E

Round 6
Start       72 1E B2 00 BA 06 20 6D CB D4 BC E7 04 FA 65 4E
SubBytes    40 72 37 63 F4 6F B7 3C 1F 48 65 94 F2 2D 4D 2F
ShiftRows   40 6F 65 2F F4 48 4D 63 1F 2D 37 3C F2 72 B7 94
MixColumns  7B 1E 94 94 05 D0 83 C4 42 20 18 43 4A 40 52 FB
Round key   71 C7 4C C2 8C 29 74 BF 83 E5 EF 52 CF A5 A9 EF
AddRoundKey 0A D9 D8 56 89 F9 F7 7B C1 C5 F7 11 85 E5 FB 14

Round 7
Start       0A D9 D8 56 89 F9 F7 7B C1 C5 F7 11 85 E5 FB 14
SubBytes    67 35 61 B1 A7 99 68 21 78 A6 68 82 97 D9 0F FA
ShiftRows   67 99 68 FA A7 A6 0F B1 78 D9 61 21 97 35 68 82
MixColumns  EC 0C 3B B7 1A 50 D7 22 C0 53 00 72 80 C7 EF E0
Round key   37 14 93 48 BB 3D E7 F7 38 D8 08 A5 F7 7D A1 4A
AddRoundKey DB 18 A8 FF A1 6D 30 D5 F8 8B 08 D7 77 BA 4E AA

Round 8
Start       DB 18 A8 FF A1 6D 30 D5 F8 8B 08 D7 77 BA 4E AA
SubBytes    B9 AD C2 16 32 3C 04 03 41 3D 30 0E F5 F4 2F AC
ShiftRows   B9 3C 30 AC 32 3D 2F 16 41 F4 C2 03 F5 AD 04 0E
MixColumns  B1 3D 0A 9F 1A 2F 6B 68 44 EC 2F F3 17 B6 42 B1
Round key   48 26 45 20 F3 1B A2 D7 CB C3 AA 72 3C BE 0B 38
AddRoundKey F9 1B 4F BF E9 34 C9 BF 8F 2F 85 81 2B 08 49 89

Round 9
Start       F9 1B 4F BF E9 34 C9 BF 8F 2F 85 81 2B 08 49 89
SubBytes    99 AF 84 08 1E 18 DD 08 73 15 97 0C F1 30 3B A7
ShiftRows   99 18 97 A7 1E 15 3B 08 73 30 84 08 F1 AF DD 0C
MixColumns  31 AC 46 6A 30 71 65 1C 3A 8C 48 31 C2 C4 EB 62
Round key   FD 0D 42 CB 0E 16 E0 1C C5 D5 4A 6E F9 6B 41 56
AddRoundKey CC A1 04 A1 3E 67 85 00 FF 59 02 5F 3B AF AA 34

Round 10
Start       CC A1 04 A1 3E 67 85 00 FF 59 02 5F 3B AF AA 34
SubBytes    4B 32 F2 32 B2 85 97 63 16 CB 77 CF E2 79 AC 18
ShiftRows   4B 85 77 18 B2 CB AC 32 16 79 F2 63 E2 32 97 CF
Round key   B4 8E F3 52 BA 98 13 4E 7F 4D 59 20 86 26 18 76
AddRoundKey FF 0B 84 4A 08 53 BF 7C 69 34 AB 43 64 14 8F B9
```
</details>

<b>补充 · Avalanche effect 的差异位数怎么算（课件 p. 25）</b>

用同一密钥加密两份明文。把第一份开头的 01 改成 00，其余字节相同，所以一开始只变了 1 bit。对每轮的两份输出<b>逐 byte XOR，再数结果里有几个 1</b>。例如 Round 1 首四 bytes 的 XOR 是 A1 DD DD 7C，分别有 3、6、6、5 个 1，其余都是 0，所以总共差 20 bits。

```txt
Round  XOR difference                     Different bits
 0     01000000000000000000000000000000    1
 1     A1DDDD7C000000000000000000000000    20
 2     A25151F39C9CBF23C45793C4C3824141    58
 3     9D1C1BDF34994043344AD07200E1E3FE    59
 4     BB887581C6737AA182A952F3A2F50C49    61
 5     093617D5576212EA2BD27C7EBFCD364C    68
 6     311B00E0F0747DBF3FF356C91449E30E    64
 7     44A01DBA814EF7D7786ECC6CE9EF14E1    67
 8     D93D01AECF86D01178D1367899DE97C9    65
 9     79CB07E08C4E8EA72086BF83E3F82831    61
10     9E200D738555BFB18822893F8330BC49    58
```

<b>补充 · AES 解密的逆操作（课件 p. 26）</b>

用加密的最后一把轮密钥先做 AddRoundKey。中间各轮依次做 InvShiftRows → InvSubBytes → AddRoundKey → InvMixColumns。最后做 InvShiftRows、InvSubBytes 和用原密钥的 AddRoundKey。InvShiftRows 把四行分别循环右移 0、1、2、3 格。InvMixColumns 的第一行系数是 0E、0B、0D、09，其余各行把前一行循环右移一格，仍用 GF$(2^8)$ 乘法与 XOR。 [NIST FIPS 197 · InvCipher](https://csrc.nist.gov/files/pubs/fips/197/final/docs/fips-197.pdf#page=23)

### Digital signature

<b>What is a digital signature?</b>

A digital signature is a cryptographic mechanism that verifies the authenticity and integrity of a digital message using the sender’s private key for signing and public key for verification.

<b>Three functions</b>

- <b>Authentication</b> → verifies the identity of the signer
- <b>Integrity</b> → ensures that the message has not been modified
- <b>Non-repudiation</b> → prevents the signer from denying the signature, assuming the private key remains secure.

### RSA signature scheme

<b>补充 · RSA 签名与验签（课件 pp. 34–37）</b>

1. <b>生成密钥</b>：选两个质数 $p,q$，令 $n=pq$、$\varphi(n)=(p-1)(q-1)$。选 $e$ 使 $\gcd(e,\varphi(n))=1$，再求 $d=e^{-1}\bmod\varphi(n)$。私钥指数 $d$ 用来签名，公钥 $(e,n)$ 用来验签。
2. <b>签名</b>：用私钥算 $S=M^d\bmod n$，发送 $(M,S)$。
3. <b>验签</b>：用公钥算 $V=S^e\bmod n$，比较 $V$ 和 $M$。因为 $S^e\equiv M^{de}\equiv M\pmod n$，正确签名会通过。Lecture 3 的 RSA 操作方向是用接收方公钥加密，接收方私钥解密。

<b>补充 · 例题 · 从求逆元到验签（课件 p. 35）</b>

$p=47,q=71$，所以 $n=47\times71=3337$，$\varphi(n)=46\times70=3220$。取 $e=1019$，用扩展欧几里得算法找 $d$。

$$
\begin{aligned}
3220&=3(1019)+163\\
1019&=6(163)+41\\
163&=3(41)+40\\
41&=1(40)+1
\end{aligned}
$$

回代得 $1=41-40=4(41)-163=4(1019)-25(163)=79(1019)-25(3220)$。因此 $d=79$，公钥 $(1019,3337)$，私钥 $(79,3337)$。

<b>模幂怎么手算</b>：从 $a^1\bmod n$ 开始，每一行把上一行的余数平方，再对 $n$ 取模。最后只乘指数拆解需要的那些行，乘一次就取一次模。下面两列都模 $3337$。

| 幂次 | $688$ 的幂余数 | $1570$ 的幂余数 |
| --- | --- | --- |
| 1 | 688 | 1570 |
| 2 | 2827 | 2194 |
| 4 | 3151 | 1682 |
| 8 | 1226 | 2685 |
| 16 | 1426 | 1305 |
| 32 | 1243 | 1155 |
| 64 | 18 | 2562 |
| 128 |  | 3302 |
| 256 |  | 1225 |
| 512 |  | 2312 |

- <b>签名</b>：$M=688$，$79=64+8+4+2+1$。选中对应行，按从小到大逐项相乘取模，中间余数依次是 $688\to2842\to1971\to458\to1570$。所以 $S=1570$。
- <b>验签</b>：$1019=512+256+128+64+32+16+8+2+1$。用右列对应行，逐项相乘的余数是 $1570\to796\to1580\to2971\to1069\to2438\to1432\to2275\to688$。恢复出 $M=688$，验签通过。

<b>补充 · 先哈希再签名（课件 pp. 36–38）</b>

发送方计算消息的摘要，再签名。接收方对收到的消息重新计算摘要，并用公钥验证签名与摘要是否匹配。课件用 SHA-1 演示摘要过程。SHA-1 输出 160 bits，也就是 40 个十六进制字符，现代签名使用适当的安全哈希与签名编码。 [NIST · Hash Functions](https://csrc.nist.gov/projects/hash-functions/nist-policy-on-hash-functions)

SHA-1 的填充示例：“abc” 是 24 bits，字节为 61 62 63。先接一个 1 bit，再补 423 个 0 bits 到 448 位，末尾接 64-bit 长度 24，凑满一个 512-bit block。按 big-endian 拆成 16 个 32-bit words，$W_0$ 为 61626380，$W_1$ 到 $W_{14}$ 为 0，$W_{15}$ 为 00000018。之后扩展到 80 个 words，例如 $W_{16}$ 是 $W_{13}\oplus W_8\oplus W_2\oplus W_0$ 循环左移 1 bit，得 C2C4C700。最终摘要为 a9993e364706816aba3e25717850c26c9cd0d89d。 [RFC 3174 · SHA-1 算法与测试](https://www.rfc-editor.org/rfc/rfc3174.html)

<b>补充 · RSA 运算量估算（课件 p. 40）</b>

按课件用的立方近似，密钥从 1024 bits 增到 2048 bits，签名计算量的倍数为 $(2048/1024)^3=2^3=8$。这是题目估算模型，实际耗时还取决于实现。

### Discrete logarithm problem (DLP)

![Lecture 4 figure 2](figures/lecture-04-figure-02.png)

<b>补充 · DLP 题目怎么逐项算（课件 pp. 42–45）</b>

给 $g,p,h$，求指数 $a$ 使 $g^a\equiv h\pmod p$。小数值可以从 $a=0$、余数 $1$ 开始。下一行用「上一行的余数乘 $g$，再模 $p$」。找到目标 $h$ 时，那一行的指数就是答案。若 $g$ 是原根，取 $0\le a<p-1$ 时解唯一。

| 指数 $a$ | 计算（模 $7$） | $3^a\bmod7$ |
| --- | --- | --- |
| 0 | 起点 | 1 |
| 1 | $1\cdot3\bmod7$ | 3 |
| 2 | $3\cdot3\bmod7$ | 2 |
| 3 | $2\cdot3\bmod7$ | 6 |
| 4 | $6\cdot3\bmod7$ | 4 |
| 5 | $4\cdot3\bmod7$ | 5 |
| 6 | $5\cdot3\bmod7$ | 1（回到起点） |

课件前三个答案分别是 $\operatorname{dlog}_{3,7}(2)=2$、$\operatorname{dlog}_{3,7}(6)=3$、$\operatorname{dlog}_{3,7}(5)=5$。截图中的目标是 $4$，读第 4 行得 $\operatorname{dlog}_{3,7}(4)=4$。课件最后一题用 $g=2,p=11$，从 $2^0\bmod11=1$ 开始，连续乘 $2$ 取模得到 $2,4$，所以 $\operatorname{dlog}_{2,11}(4)=2$。

### ElGamal signature scheme

<b>Advantages</b>

- strong security foundation based on the DLP
- relatively simple mathematical principles

<b>Disadvantages</b>

- reuse attacks
- large signature size
- key management
- no implicit timestamping

<b>Why must k never be reused in ElGamal?</b>

Reusing the same random integer k for different messages may allow an attacker to recover the private key x, compromising the security of the signature scheme.

<b>补充 · ElGamal 做题流程（课件 pp. 47–48）</b>

1. <b>生成密钥</b>：取质数 $p$、原根 $g$ 和私钥 $x$，算 $y=g^x\bmod p$。公布 $(p,g,y)$。
2. <b>签名</b>：把要签的整数记作 $X$。课件有的题直接给 $X$，有的用 $X=H(M)$。选一次性随机数 $k$，确认 $\gcd(k,p-1)=1$。用扩展欧几里得算法求 $k^{-1}\bmod(p-1)$。算 $r=g^k\bmod p$，再算 $s=k^{-1}(X-xr)\bmod(p-1)$。签名是 $(r,s)$。
3. <b>验签</b>：算 $g^X\bmod p$ 和 $y^r r^s\bmod p$。按课件 p. 51 检查 $0<r<p$、$0<s<p-1$。两边相等且范围正确时通过。 [Handbook of Applied Cryptography · ElGamal](https://gulf.edu.sa/assets/lib/cs/handbook-of-applied-cryptography.pdf#page=454)

<b>补充 · 为什么签名模 p−1，验签模 p</b>

在模 $p-1$ 下，$kk^{-1}\equiv1$。把签名公式 $s\equiv k^{-1}(X-xr)$ 两边乘 $k$、再加 $xr$，得到 $xr+ks\equiv X\pmod{p-1}$。两个指数相差若干个 $p-1$。对 $p$ 取模时，每多一个 $p-1$ 就多乘一个 $g^{p-1}\equiv1\pmod p$，所以幂的余数相同。

$$
g^X\equiv g^{xr+ks}=(g^x)^r(g^k)^s\equiv y^r r^s\pmod p
$$

<b>记忆</b>：算 $y$、算 $r$、验签都模 $p$。求 $k^{-1}$、算 $s$ 和整理指数同余都模 $p-1$。

<b>补充 · 例题 1 · p = 11，g = 2（课件 p. 49）</b>

1. <b>密钥</b>：$x=3$，所以 $y=2^3\bmod11=8$。
2. <b>求逆</b>：题给 $X=9$、$k=7$。$10=7+3$，$7=2(3)+1$，回代 $1=3(7)-2(10)$，故 $k^{-1}=3\bmod10$。
3. <b>算签名</b>：$2^4\bmod11=5$，$r=2^7\bmod11=(5\cdot4\cdot2)\bmod11=7$。$X-xr=9-21=-12\equiv8\pmod{10}$，所以 $s=3\cdot8\bmod10=4$。发送 $X=9$ 与 $(r,s)=(7,4)$。
4. <b>验签</b>：$2^8\equiv5^2\equiv3$，所以 $2^9\equiv6$。右边 $8^2\equiv9$、$8^4\equiv4$、$8^7\equiv4\cdot9\cdot8\equiv2$。又 $7^2\equiv5$、$7^4\equiv3$，所以 $8^7\cdot7^4\equiv2\cdot3=6\pmod{11}$。

<b>补充 · 例题 2 · p = 23，g = 5（课件 pp. 50–51）</b>

课件给 $x=8,M=7$，公式用 $H(M)$，但没有给具体摘要或 $k$。这里把 <b>7 当作待签整数 </b><b>$X$</b>，并取 $k=7$ 补齐数值例题。题目若另给 $H(M)$，就把摘要代进 $X$。

1. <b>密钥</b>：$5^2\equiv2$、$5^4\equiv4$、$5^8\equiv16\pmod{23}$，所以 $y=16$。
2. <b>求逆</b>：$22=3(7)+1$，因此 $1=22-3(7)$，$k^{-1}\equiv-3\equiv19\pmod{22}$。
3. <b>签名</b>：$r=5^7\bmod23=(4\cdot2\cdot5)\bmod23=17$。$7-8\cdot17=-129\equiv3\pmod{22}$，$s=19\cdot3\bmod22=13$，所以 $(r,s)=(17,13)$。
4. <b>验签</b>：左边 $5^7\bmod23=17$。右边 $16^2,16^4,16^8,16^{16}$ 的余数是 $3,9,12,6$，所以 $16^{17}\equiv6\cdot16\equiv4$。$17^2,17^4,17^8$ 的余数是 $13,8,18$，所以 $17^{13}\equiv18\cdot8\cdot17\equiv10$。右边 $4\cdot10\bmod23=17$，验签通过。

<b>补充 · 聊天里的练习 · p = 11，g = 3，x = 3，y = 5</b>

(a) 要用到 (b) 才给出的 $M=7$。题目也没指定 $k$，取 $k=9$，$\gcd(9,10)=1$，且 $9\cdot9=81\equiv1\pmod{10}$。

1. <b>签名</b>：$3^2\equiv9$、$3^4\equiv4$、$3^8\equiv5\pmod{11}$，故 $r=3^9\bmod11=4$。$s=9(7-3\cdot4)\bmod10=(-45)\bmod10=5$，所以 $(r,s)=(4,5)$。
2. <b>验签</b>：左边 $3^7\equiv4\cdot9\cdot3\equiv9$。右边 $5^2\equiv3$、$5^4\equiv9$，且 $4^2\equiv5$、$4^4\equiv3$、$4^5\equiv1\pmod{11}$，于是 $5^4\cdot4^5\equiv9$，通过等式检查。
3. <b>把两个模数连起来</b>：$xr+ks=3\cdot4+9\cdot5=57$，比 $M=7$ 多 $5$ 个 $10$。$3^{57}=3^7(3^{10})^5\equiv3^7\pmod{11}$。题给的 3 在模 11 下的阶是 5，可用于这个等式练习。课件的标准密钥生成要求 $g$ 是原根。

### Blind signature

A blind signature is a cryptographic protocol that allows a signer to sign a message without knowing its original content.

<b>Chaum’s blind signature</b>

Uses RSA to realize a blind signature.

![Lecture 4 figure 3](figures/lecture-04-figure-03.png)

<b>补充 · 盲化、签名、去盲、验签（课件 pp. 56–58）</b>

Alice 留住原消息 $m$ 和盲化因子 $k$。Bob 的公钥为 $(e,n)$，私钥指数为 $d$。选 $k$ 时检查 $\gcd(k,n)=1$，这样 $k$ 才能在模 $n$ 下求逆。

| 步骤 | 谁计算 | 算式与传递内容 |
| --- | --- | --- |
| Blinding | Alice | $m'=mk^e\bmod n$，只把 $m'$ 发给 Bob |
| Signing | Bob | $s'=(m')^d\bmod n$，把 $s'$ 返回给 Alice |
| Unblinding | Alice | $s=k^{-1}s'\bmod n$，得到原消息的签名 |
| Verification | 验签者 | 拿到 $(m,s)$ 和公钥，计算 $s^e\bmod n$ 并与 $m$ 比较 |

去盲的原因是 $(mk^e)^d\equiv m^d k^{ed}\equiv m^d k\pmod n$。乘 $k^{-1}$ 就留下 $s\equiv m^d\pmod n$。验签时 $s^e\equiv m^{de}\equiv m\pmod n$。签名验证来源和完整性，盲化让 Bob 在签发时只看到 $m'$。 [RFC 9474 · RSA Blind Signature Protocol](https://www.rfc-editor.org/rfc/rfc9474.html#section-4)

<b>课件勘误（p. 59） · 原参数与计算结果有误</b>

$n=77=7\cdot11$ 给出 $\varphi(n)=60$。原来的 $e=3$ 与 $60$ 有公因数 $3$，所以 $3$ 没有模 $60$ 的逆元，$d=51$ 无法和 $e=3$ 组成这道题的 RSA 密钥。逐项复算原页所写的式子，$576\bmod77=37$、$38^{51}\bmod77=27$、$4118\bmod77=37$、$43^3\bmod77=43$。末尾的 43 也无法验成原消息 9。

<b>补充 · 修正例题 · 保留 n = 77、m = 9、k = 4，重选 e 和 d</b>

1. <b>生成密钥</b>：取 $e=13$，$\gcd(13,60)=1$。由于 $13\cdot37-60\cdot8=1$，取 $d=37$。公钥为 $(13,77)$。
2. <b>盲化</b>：$4^2,4^4,4^8$ 模 $77$ 的余数为 $16,25,9$，所以 $4^{13}\equiv9\cdot25\cdot4\equiv53\pmod{77}$。于是 $m'=9\cdot53\bmod77=15$，把 $15$ 交给签名者。
3. <b>签名</b>：把 $15$ 反复平方取模，幂次 $2,4,8,16,32$ 的余数为 $71,36,64,15,71$。因为 $37=32+4+1$，所以 $s'=15^{37}\bmod77=(71\cdot36\cdot15)\bmod77=71$。
4. <b>去盲</b>：$4\cdot58-77\cdot3=1$，所以 $k^{-1}=58$。$s=58\cdot71\bmod77=4118\bmod77=37$。
5. <b>验签</b>：给验签者 $(m,s)=(9,37)$。$37^2\equiv60$、$37^4\equiv58$、$37^8\equiv53\pmod{77}$，所以 $s^{13}\equiv53\cdot58\cdot37\equiv9\pmod{77}$，等于 $m=9$，通过。

---
