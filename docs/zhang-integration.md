# 张负责的世界模型、轨迹与测评

在仓库根目录用 Python 3.10 或更高版本运行下方命令。Windows 也可双击 `D2-check.cmd`。若默认 Python 版本过低，启动脚本会尝试用 `py -3` 选择新版解释器。

```sh
python -B -X utf8 d2_check.py
```

检查成功后，在浏览器里打开 `outputs/zhang_mock/demo.html`。脚本会重新生成本地结果与复测回执。无需配置 API 密钥，也不会向承运人或审批人发起请求。

## 分步复现

| 命令 | 检查内容 |
| --- | --- |
| `python -B -m unittest discover -s tests -p "test_zhang*.py"` | 检查状态转移、候选动作前瞻、轨迹回放、评分和 Agent 对接 |
| `python -B -m src.zhang_prar` | 调用团队的 run_prar 和 MockProvider，读取实际执行的动作与工具记录，在 outputs/zhang_prar 下生成 output.json、reflection.json、trajectory.jsonl 和 score.json |
| `python -B -m src.run_experiment` | 独立生成 A1、A3 两步固定演示和测评结果 |
| `python -B -m src.d2_report` | 生成门控用例、情景对照和本机耗时记录 |
| `python -B demo/app.py` | 将演示数据和界面资源打包为离线工作台 |

如已安装 jsonschema 或 fastjsonschema，可在 zhang_prar 和 run_experiment 命令末尾加 `--validate`。校验覆盖团队原有的五份 Schema。状态和轨迹另用 `schemas/zhang/` 中的约束复查。

## 联调时怎样读结果

- 团队主案例的 ETA 未知。工作台在副本中补入模拟日期，补充规则单独保存在 `demo/zhang_rules.json`。团队案例与知识库保持原样。
- 当前主案例的离线 PRAR 执行一次 A1。建立人工待办不计作已执行 A3。两步演示用于检查回放和评分，不代表 Agent 执行了两次动作。
- 先落盘并回放轨迹，再由测评环节读取主案例 Gold。七项得分反映离线样例的规则校验结果，不能据此推断真实模型准确率或线上业务时效。
- 本次联调用真实案例对象调用 Agent。原有 `src.smoke_test` 的空参数占位调用与当前 Agent 接口不兼容，单独运行该脚本仍可能报错。
