# 开发与复现环境

以下为本次整理时的本机配置，并非最低版本要求。原实验另有[采集记录](experiments/baseline/environment.txt)。

| 组件 | 本机版本 | 用途 |
| --- | --- | --- |
| 系统 | Arch Linux，WSL2，x86_64，Linux 6.18.58.1 | 进程组、信号、伪终端和 /proc |
| G++ / GNU Make | 16.2.1 / 4.4.1 | C++17 构建，无第三方 C++ 库 |
| Python 3 | 3.14.10 | 测试和实验仅使用标准库，要求 Python 3.9+ |
| clang-format | 23.1.7 | 可选，检查或统一 C++ 格式 |
| uv / Matplotlib | 0.14.0 / 3.11.2 | 仅生成图表时需要，独立环境使用 Python 3.10+ |

## 从干净目录开始

在仓库根目录运行。Linux 发行版需提供 G++、GNU Make、标准开发头文件及常用命令（包括 /bin/sh、echo、true、sleep）。

```sh
make clean && make
./tsh
# 输入 exit 返回宿主 Shell 后：
make test
```

T08 的测试专用程序需要支持 `--wrap=waitpid` 的链接器（如 GNU ld），无需额外 Python 包。
测试需能分配伪终端，并读取当前用户子进程的 `/proc/<pid>/task/<pid>/children`。
在容器或权限受限环境中，先检查是否提供这些接口。无需 root 权限。

## 可选工具

- 安装 clang-format 后运行 `make format-check`。
- 安装 uv 后运行 `make analyze-baseline`，首次运行可能需要联网下载锁定的依赖。生成统计表后使用 `cmp` 比对。
- 只查看结果无需安装绘图工具，直接打开[归档图表](docs/figures/registration-race.svg)。
