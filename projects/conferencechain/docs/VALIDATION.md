# Studio v2：实际验证记录

本记录对应 2026-11-10 的本地验证，所有数字来自实际运行。它描述本次版本和示例结果，不代表评分承诺或普遍性能结论。

## 自动检查

- 完整 Python 测试套件：**45 项通过**，包括旧版兼容、v2 账本、真实 localhost HTTP 请求、权限、节点恢复、收据与实验重放。
- 最后一轮实验校验器加强后，针对收据/实验的两项测试再次通过，覆盖修改均值、阶段、滚动平均、交换 fixed/adaptive 标签等情况。
- Python 测试使用 Python 3.10.12、系统 cryptography 3.4.8。
- 浏览器集成使用现有 Google Chrome，以及独立开发环境中的 Playwright / cryptography 50.0.2；未更改系统 Python 依赖。

浏览器检查证据：[browser-qa.json](evidence/browser-qa.json)。13 个实际检查项：钱包生成和加密下载、含中文姓名的 WebCrypto/Python 签名互通、注册与签到确认、两类查询、本地收据核验、篡改收据拒绝、错误密码和钱包重导入、离线追块、五类攻击探针、完整 120 块实验、实验取消、手机宽度布局、HTTP 交易体不包含私钥/密码/加密钱包字段。

## 一轮完整实验

样本运行 ID：`6fa64d98fd87`。固定/自适应各 60 块，目标 60ms，调整窗口 5 块，每阶段 20 块。中间阶段实际哈希尝试限速降为原先 1/4，最后阶段恢复。没有伪造时间或指定成功 nonce。

| 模式 | 阶段 | 全阶段平均出块间隔 | 最后十块平均间隔 |
| --- | --- | ---: | ---: |
| 固定目标 | 稳态 | 64.80ms | 67.30ms |
| 固定目标 | 降低上限 | 215.40ms | 206.00ms |
| 固定目标 | 恢复上限 | 61.45ms | 76.90ms |
| 自适应目标 | 稳态 | 79.90ms | 42.20ms |
| 自适应目标 | 降低上限 | 142.85ms | 49.40ms |
| 自适应目标 | 恢复上限 | 82.60ms | 134.70ms |

这轮数据显示降低速率后，自适应模式经过滞后调整，后十块平均间隔回到目标附近；恢复阶段也出现了明显波动，并非每阶段都更优。小窗口和随机 PoW 会产生噪声，不能以单轮均值宣称稳定收敛或统计显著。

可检查的完整原始结果：[lab-sample.json](evidence/lab-sample.json)。它包含每个区块头、创世配置、逐块时间和全部阶段汇总。以下命令已实际通过：

```bash
python3 -m conference verify-lab --file docs/evidence/lab-sample.json
```

结果为 fixed/adaptive 各 60 块有效。验证器重放 PoW、链接与难度规则，并检查配置对照、阶段、滚动平均和汇总值；它不证明真实硬件算力或外部链可信性。

## 截图与收据

- [参会者工作区](evidence/attendee.png)
- [浏览器收据核验](evidence/receipt.png)
- [节点离线落后](evidence/node-offline.png)
- [攻击拒绝与网络日志](evidence/attacks.png)
- [完整实验图表](evidence/difficulty-lab.png)
- [可离线校验的示例收据](evidence/sample-receipt.json)

```bash
python3 -m conference verify-receipt --file docs/evidence/sample-receipt.json
```

示例收据内部密码学校验通过；没有提供独立可信区块哈希时，`anchored` 会正确显示为 false。

## 范围

节点传输是同一进程中的模拟，未验证真实分布式部署、网络丢包下的活性或敌对多数攻击。浏览器检查验证了列出的操作和一个手机尺寸，没有声称覆盖所有浏览器与设备。报告与 PPT 还需要填写成员实际贡献，选择所用运行证据，并完成排练。
