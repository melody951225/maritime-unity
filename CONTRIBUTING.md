# 贡献指南

感谢参与海上无人系统虚实联合仿真平台开发。

## 开发环境

- Python 3.10 或更高版本
- Unity 2022.3.62f1c1
- Git
- Linux、Windows 均可进行 Python 核心开发

首次配置 Python 环境

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
```

## 本地验证

```bash
python3 -m unittest discover -s tests -v
bash verify_unity.sh
```

修改 Unity C# 脚本后，请在提交前运行 `verify_unity.sh`。没有图形界面时可使用 `xvfb-run`，也可设置 `SEA_GPU=software` 进行软件渲染验证。

## 分支和提交

- `main` 保持可运行状态
- 新功能使用 `feature/<short-name>` 分支
- 缺陷修复使用 `fix/<short-name>` 分支
- 提交信息使用动词开头，例如 `Add UUV model selector`
- 一个提交尽量只包含一个逻辑变更

## Pull Request

Pull Request 请说明变更目的、测试命令和已知限制。涉及 Unity 画面、模型或场景的修改，请附截图或录屏。涉及协议或配置格式的修改，请同步更新 `README.md` 和 `contracts/`。

## 代码约定

- Python 使用 4 个空格缩进，新增公共接口添加类型或文档说明
- Unity C# 保持现有脚本职责边界，场景渲染、网络状态和传感器界面分别修改对应脚本
- 不提交 `Library/`、`Temp/`、`.work/`、日志、模型权重和本地密钥
