# 第三方依赖与版权

本目录代码为本次独立实现，未复制、包含或执行旧私有 M03 源码。仅本目录新增自有代码、说明、合成示例和独立 CI 采用 MIT，见 LICENSE；不代表仓库其他文件及研究作品获同一许可。第三方各包仍保留自己的许可；下表为锁定版本实际安装后的原版许可证全文及 SHA256。许可证文件随源码分发；依赖程序及 node_modules **不随包分发**，由使用者 npm 安装，原包声明不移除。

| 包 | 版本 | 上游许可 | 原版许可证全文 | 全文 SHA256 |
|---|---|---|---|---|
| argparse | 3.0.5 | PSF-2.0 | [argparse-LICENSE](third-party-licenses/argparse-LICENSE) | `ab745c5061d1dea43a3885e5b4b6befc7e983954954775c5736debeefcdfd89b` |
| entities | 8.1.0 | BSD-2-Clause | [entities-LICENSE](third-party-licenses/entities-LICENSE) | `cb992345949ccd6e8394b2cd6c465f7b897c864f845937dbf64e8997f389e164` |
| linkify-it | 6.1.3 | MIT | [linkify-it-LICENSE](third-party-licenses/linkify-it-LICENSE) | `95e3f7f0e81e9b4940cdfaa1956aaff5e4dfd2fb1565041e7c78eb9a606f23e3` |
| markdown-it | 15.3.0 | MIT | [markdown-it-LICENSE](third-party-licenses/markdown-it-LICENSE) | `792c48c5a849a15fdf9e37e8bcf9e6d1dd13b32b46c642a748a0a46a9919d473` |
| mdurl | 2.1.0 | MIT | [mdurl-LICENSE](third-party-licenses/mdurl-LICENSE) | `6b6a356c4337e2446841f30f3cdf7e7023af8c5260b5e347c0f987b9f6aa2644` |
| punycode.js | 2.3.1 | MIT | [punycode.js-LICENSE-MIT.txt](third-party-licenses/punycode.js-LICENSE-MIT.txt) | `483acb265f182907d1caf6cff9c16c96f31325ed23792832cc5d8b12d5f88c8a` |
| uc.micro | 3.0.0 | MIT | [uc.micro-LICENSE.txt](third-party-licenses/uc.micro-LICENSE.txt) | `483acb265f182907d1caf6cff9c16c96f31325ed23792832cc5d8b12d5f88c8a` |
 
安装时按 package-lock.json 的 npm registry 和 SHA512 校验。非供应链安全审计，不对未知版本授予许可。使用成熟 [markdown-it](https://github.com/markdown-it/markdown-it) CommonMark AST；不使用商业模型调用。
