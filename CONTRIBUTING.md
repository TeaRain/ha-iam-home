# 参与共建

感谢愿意一起完善这个集成！目前最需要的是 **为 IAM 其他品类添加设备适配器** 和 **补充型号验证**。

## 目录结构

```
custom_components/iam_home/
├── api.py              # 心够云 REST 客户端（登录、设备列表、Fog 属性读写、产品配置）
├── config_flow.py      # 登录 / 重新认证 / 重新配置 / 多设备选择
├── coordinator.py      # 单个设备的轮询与指令下发（DataUpdateCoordinator）
├── entity.py           # 设备信息与实体基类
├── fan.py / switch.py / sensor.py / number.py  # 通用平台，由适配器驱动
├── adapters/
│   ├── base.py         # FanSpec / SwitchSpec / SensorSpec / NumberSpec 与 DeviceAdapter 基类
│   ├── kj.py           # 空气净化器适配器（已实测 KJ800F-M8）
│   └── __init__.py     # 自动发现 adapters/*.py 中的 ADAPTER
├── strings.json / translations/  # 配置流与实体名称翻译
└── brand/              # 集成图标
```

核心云通道（登录、`index/homepage`、`product/listInfo`、`devOperate/findDevAllProperties`、`devOperate/operCmd`）对所有 `Fog` 设备是通用的，新增品类通常只需要新增一个适配器文件、翻译与设备清单条目。

## 添加一个新品类适配器

1. 在 `adapters/` 下新建 `<品类小写>.py`（例如 `js.py` 对应加湿器品类 `JS`），继承 `DeviceAdapter`，并在文件末尾暴露 `ADAPTER`：

```python
from collections.abc import Mapping
from typing import Any

from homeassistant.components.sensor import SensorStateClass

from .base import DeviceAdapter, FanSpec, SensorSpec, SwitchSpec

class JSAdapter(DeviceAdapter):
    category = "JS"

    def fan_spec(self, config: Mapping[str, Any]) -> FanSpec | None:
        return FanSpec(
            power_property="PowerSwitch",
            speed_property="HumidifySpeedLevel",
            speed_max=3,
        )

    def switch_specs(self, config: Mapping[str, Any]) -> list[SwitchSpec]:
        return [
            SwitchSpec("dry", "dry", "FilterDrySwitch", "mdi:weather-windy"),
        ]

    def sensor_specs(self, config: Mapping[str, Any]) -> list[SensorSpec]:
        return [
            SensorSpec(
                key="humidity",
                translation_key="humidity",
                value_fn=lambda data, cfg: data.get("CurrentHumidity"),
                unit="%",
                state_class=SensorStateClass.MEASUREMENT,
            ),
        ]


ADAPTER = JSAdapter()
```

适配器会被 `adapters/__init__.py` 自动发现，不需要修改注册表。

2. 在 `strings.json` 与 `translations/en.json`、`translations/zh-Hans.json` 的 `entity.<platform>.<translation_key>.name` 添加实体名称。

3. 在 `docs/supported-devices.md` 的表格中添加对应品类行（只有实机验证过的型号才可标记为「已实测」）。

4. 本地校验（不依赖 Home Assistant 环境）：

```bash
python3 scripts/check_adapters.py
```

脚本会检查适配器 `ADAPTER`/`category` 唯一性、翻译键是否存在、设备清单是否与适配器一致；CI 也会自动执行。

## 注意事项

- `config` 参数即 config entry 的 `data`，包含 `product_category`、`product_type`、`model`、`filter_max_runtimes`（产品配置的 `filterMaxRuntime`/`filter2MaxRuntime`/`filter3MaxRuntime`）、`func_list`（产品配置的 `funcList`，例如 `hasTrust`）。
- 请根据**实际设备**验证属性的取值范围、枚举和单位（例如净化器 `WorkMode 1=智能/2=睡眠`、`TimingOff` 单位小时而 `TimingRemain` 单位分钟），不要把未经验证的规则套到其他品类。
- 不同后端（目前仅支持 `iotPaasType=1` 的 Fog 设备）需要扩展 `api.py`。
- **不要提交**账号、密码、令牌、设备序列号、完整诊断数据或未脱敏日志。
- 提交前请在自己运行的 Home Assistant 中配置验证，并保持改动尽量小、单个 PR 只做一件事。
