> [!WARNING]
> 本项目为非官方 Home Assistant 集成，未获得 IAM 或心够智家（Xingoo）的授权、认可或支持。
> 接口来自对 App 的分析，可能随官方 App/云端更新失效；项目仅供学习、交流与技术研究使用，请自行评估风险。

---

<p align="center">
  <img src="custom_components/iam_home/brand/icon.png" alt="IAM Smart Home" width="140" />
</p>

<h1 align="center">IAM Smart Home</h1>

<p align="center">
  <img src="https://img.shields.io/badge/Home%20Assistant-Custom%20Integration-41BDF5" alt="Home Assistant Custom Integration" />
  <img src="https://img.shields.io/badge/status-experimental-orange" alt="Experimental" />
  <img src="https://img.shields.io/badge/license-GPL--3.0--only-blue" alt="GPL-3.0-only" />
</p>

## 项目说明

这是一个 Home Assistant 自定义集成，用于通过**心够智家（心够 / Xingoo）** 云端接入 IAM 智能家电。

IAM 不同品类的设备属性差异很大，本项目**不提供覆盖全部 IAM 产品的通用协议转换器**。云端账号、设备发现和 Fog 通道指令下发是通用的；每个品类通过 `custom_components/iam_home/adapters/` 下的一个适配器文件声明实体映射。仅当拥有实际设备的用户完成测试并贡献 / 验证适配器后，该品类才会被列为支持。

当前已适配的品类与型号见 [已接入设备](docs/supported-devices.md)，该清单以仓库中实际存在的适配器文件为准。

## 已接入设备

- 空气净化器（`KJ`）：已实测 IAM KJ800F-M8（productType 9）

完整清单及待验证型号见 [docs/supported-devices.md](docs/supported-devices.md)。

### 支持的能力（KJ 空气净化器）

| 平台 | 实体 | 设备属性 | 说明 |
| --- | --- | --- | --- |
| `fan` | 空气净化器 | `PowerSwitch`, `WindSpeed`, `WorkMode` | 开关、5 档风速（20%–100%，步进 20%）、预设模式「智能 / 睡眠」 |
| `switch` | UV | `UVSwitch` | 光催化 / UV |
| `switch` | 负离子 | `IonsSwitch` | |
| `switch` | 童锁 | `ChildLockSwitch` | |
| `switch` | 智能托管 | `Trusteeship` | 仅当产品配置 `hasTrust=1` 时出现 |
| `sensor` | PM2.5 | `PM25` | 属性含 `level` / `level_name`（1 优 / 2 良 / 3 中 / 4 差） |
| `sensor` | 甲醛 | `HCHO` | mg/m³，属性含等级 |
| `sensor` | 异味等级 | `TVOCLevel` | 优 / 良 / 中 / 差 |
| `sensor` | 室内温度 | `CurrentTemperature` | °C |
| `sensor` | 室内湿度 | `CurrentHumidity` | % |
| `sensor` | 滤网寿命 | `FilterRunTime` | 剩余百分比（总时长取产品配置 `filterMaxRuntime`），属性含已用/剩余/总小时 |
| `sensor` | 定时关机剩余 | `TimingRemain` | 分钟 |
| `number` | 定时关机 | `TimingOff` | 0–12 小时，`0` 取消定时 |

> 说明：UV / 负离子是**独立开关**，可与「智能 / 睡眠」任意组合，因此在 HA 中是独立 `switch` 实体而不是风扇的预设模式；「智能 / 睡眠」是互斥的 `WorkMode`，作为风扇 `preset_mode` 暴露。

## 快速上手

### 1. 安装

#### 通过 HACS 安装

在 HACS 中进入 **右上角菜单 → 自定义存储库**，添加：

```text
https://github.com/TeaRain/ha-iam-home
```

仓库类型选择 **集成（Integration）**。添加后搜索并下载 `IAM Smart Home`，然后重启 Home Assistant。

#### 手动安装

将 `custom_components/iam_home` 复制到 Home Assistant 配置目录：

```text
/config/custom_components/iam_home
```

复制完成后重启 Home Assistant。

### 2. 添加集成

进入 **设置 → 设备与服务 → 添加集成 → 搜索「IAM Smart Home」**，按页面提示完成登录：

- **手机号**：心够账号手机号；
- **密码（可选）**：填写则直接密码登录（不会触发短信）；
- **短信验证码（可选）**：填写则直接验证码登录；
- 两者都留空提交 → 发送短信验证码，同页填写验证码后再提交。

账号下有多台受支持设备时会进入设备选择页。集成只保存登录后的 token，**不保存密码**。token 过期时 Home Assistant 会提示重新认证，也可以在集成菜单里使用「重新配置」切换账号。

### 3. 重要：心够云账号是单会话

心够云同一账号每次登录都会让之前的 token 失效，即**同一个账号不能同时在手机 App 和 HA 在线**，一方登录会把另一方顶掉。

推荐做法（已实测稳定）：

1. 准备第二个心够智家账号；
2. 在**主账号** App 里把设备共享给第二个账号；
3. 手机 App 日常使用**第二个账号**；
4. HA 集成登录**主账号**（或反过来，只要两边账号不同）。

如果提示「当前账号下找不到这台设备」，说明该账号尚未收到共享或共享未完成。

## 产品适配器贡献

欢迎拥有实际设备的用户贡献适配器。每个品类的适配器位于：

```text
custom_components/iam_home/adapters/<品类>.py
```

适配器会被自动发现，不需要修改注册表文件；只需在文件末尾暴露：

```python
ADAPTER = XxxAdapter()
```

`XxxAdapter` 继承 `DeviceAdapter` 并声明唯一的 `category`（如 `KJ`），实现 `fan_spec` / `switch_specs` / `sensor_specs` / `number_specs` 按需返回实体描述。详细说明与示例见 [CONTRIBUTING.md](CONTRIBUTING.md)。

贡献前请确保：

- 使用**实际设备**验证状态读取和每个控制命令；
- 根据设备实际属性范围、枚举值和单位进行转换，不要复用未经验证的其他品类规则；
- 新增或修改适配器后，同步更新 [docs/supported-devices.md](docs/supported-devices.md) 与 `strings.json` / `translations/*.json`，并运行 `python3 scripts/check_adapters.py`；
- 不要提交账号、密码、令牌、设备序列号、完整诊断日志等敏感数据。

## 已知限制

- **仅云端**：设备没有开放局域网控制接口，依赖心够云；断网时不可用。
- 默认 15 秒轮询，状态变化有数秒延迟（写入采用乐观更新 + 2.5 秒后回读）。
- 仅支持 `Fog` 后端设备（`iotPaasType=1`）；阿里云飞燕后端（`iotPaasType=0`）尚未实现。
- 属于逆向协议，官方 App 版本或云端接口调整可能导致失效。

## 数据与隐私

本集成运行在用户自己的 Home Assistant 环境中。为完成登录和状态同步，Home Assistant 会在本地保存必要的会话 token 和集成配置数据。

请妥善保护 Home Assistant 主机、备份、日志、诊断信息和 `.storage` 目录。排查问题时，请先移除账号、令牌、设备标识等敏感信息后再分享内容。

## 反馈问题

提交 Issue 时请说明：

- 设备品类（`productCategory`）与 `productType`（可在应用日志中查看，或由集成日志提供）；
- Home Assistant 版本、集成版本；
- 问题现象与可脱敏的报错信息 / 日志。

请勿在 Issue 中粘贴完整 token、手机号、密码或其他敏感信息。

## 许可证

本项目以 [GNU General Public License v3.0 only](LICENSE)（`GPL-3.0-only`）发布。

`brand/` 下的图标取自心够智家 App，仅用于标识对应服务，相关商标/版权归其所有者所有。
