# tsh — C++17 简化 Shell

Linux 下使用 G++、GNU Make 和 POSIX API。构建不需要第三方库。

```sh
make
./tsh
```

在 tsh 中依次输入：

```text
/bin/echo A B
/bin/sleep 60 &
jobs
fg %1
```

按 Ctrl+Z 暂停，再输入 `bg %1`、`fg %1`，按 Ctrl+C 终止。
`fg` 和 `bg` 也接受不带百分号的 PID。JID 从 1 开始，空位可复用。
`exit`、`quit` 或 EOF 会强制终止仍登记的作业组并回收直接子进程。

## 功能边界

- 外部命令通过 `execvp` 执行：`ls`、`sleep` 等按启动时继承的 `PATH` 顺序查找；含 `/` 的命令（如 `./tool`、`/bin/ls`）直接按路径执行。
- 按空白分词，支持末尾 &，不支持引号、管道和重定向。
- 最多 128 个作业，每个作业一个直接子进程，PID 等于 PGID。
- Shell 保持终端前台身份，向前台作业组转发 SIGINT 和 SIGTSTP，不做终端交接。需要直接读取终端的程序可能因 SIGTTIN 暂停。

## 常用命令

在仓库根目录执行。构建只需要 Linux、G++ 和 GNU Make；验收和实验只使用 Python 3 标准库。只有绘图需要 uv。

| 命令 | 用途 |
| --- | --- |
| `make test` | 运行 T01–T12，保存 `build/acceptance.log`（[验收记录](tests/evidence/acceptance.log)） |
| `make demo` | 在干净目录运行 P03 终端剧本（[演示记录](tests/evidence/demo.log)） |
| `make experiment` | 构建两个实验版并重新采集竞态数据 |
| `make analyze` | 绘制最新一次本地实验的图表 |
| `make analyze-baseline` | 从仓库中的基准数据复绘并比对汇总表，无须运行实验 |
| `make format-check` / `make format` | 检查或格式化 C++ 源码 |
| `make clean` | 清理 `tsh` 和 `build/`，保留实验数据 |

## 文档导航

- [任务说明](docs/PBL1_Linux操作系统实战.md) · [运行环境](env.md)
- [系统架构与信号同步](docs/architecture.md)
- [自动化验收](tests/README.md)
- [竞态实验与数据分析](experiments/README.md) · [正式基准与原始日志](experiments/baseline/README.md)
