# 已接入设备

本清单以仓库中实际存在的 `custom_components/iam_home/adapters/*.py` 适配器为准。适配器按心够智家的产品品类（`productCategory`）生效；**仅当有实际设备用户完成验证后才标记为「已实测」**。未验证的型号欢迎测试后更新本清单。

| 品类 | 适配器 | 已实测型号 | 说明 |
| --- | --- | --- | --- |
| `KJ` | `adapters/kj.py` | IAM KJ800F-M8（productType 9） | 空气净化器；KJ 系列共用同一套属性映射，支持开关、5 档风速、智能/睡眠、UV、负离子、童锁、PM2.5/甲醛/异味等级/温湿度/滤网寿命、定时关机 |

## 待验证的同品类型号

以下型号来自心够云 `product/listInfo` 中 `productCategory=KJ` 的配置，理论上共用 `adapters/kj.py`，但尚未有用户实机验证，欢迎测试后更新上表：

- KJ500F-T3（productType 1）
- KJ500F-J3（productType 2）
- KJ580F-J5（productType 3，产品配置 hasTrust=1）
- KJ580F-T6（productType 4，产品配置 hasTrust=1）
- KJ780F-A1（productType 7，产品配置 hasTrust=1）
- KJ800F-M7（productType 8）
- KJ800F-M6（productType 10，产品配置 hasTrust=1）
- KJ850F-J1（productType 13，产品配置 hasTrust=1）
- KJ850F-T1（productType 14，产品配置 hasTrust=1）
- KJ1500F-X8（productType 18）
- KJ520F-A1（productType 20）

## 尚未适配的品类

心够云 `product/listInfo` 中还存在其他品类（如 `JS` 加湿器、`JW` 净水器、`JYJ`、`XDJ`、`KQ` 等），以及阿里云飞燕后端（`iotPaasType=0`）的设备。欢迎参考 `CONTRIBUTING.md` 提交适配器。
