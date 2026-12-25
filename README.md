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

## 范围与同步

- 外部命令通过 `execvp` 执行：`ls`、`sleep` 等按启动时继承的 `PATH` 顺序查找；含 `/` 的命令（如 `./tool`、`/bin/ls`）直接按路径执行。
- 按空白分词，支持末尾 &，不支持引号、管道和重定向。
- 最多 128 个作业，每个作业一个直接子进程，PID 等于 PGID。
- Shell 保持终端前台身份，向前台作业组转发 SIGINT 和 SIGTSTP，不做终端交接。需要直接读取终端的程序可能因 SIGTTIN 暂停。
- 主流程在 fork 前屏蔽 SIGCHLD、SIGINT 和 SIGTSTP，登记后才允许处理信号。前台用 sigsuspend 原子解除屏蔽并等待；后台直接返回。
- SIGCHLD 处理函数循环 waitpid，只更新固定表的 sig_atomic_t 字段。命令字符串和输出由主流程处理。

## 验证

运行 `make test`，或在构建后运行 `python3 tests/acceptance.py`。
测试使用 Python 3.9+ 标准库、Linux 伪终端与 /proc，不需要虚拟环境或第三方包。
`make test` 将本次结果写入 `build/acceptance.log`，再次运行会覆盖，`make clean` 会删除该日志。

| 编号 | 验收内容 |
| --- | --- |
| T01–T02 | 临时目录干净构建、提示符、参数传递和异常输入 |
| T03–T04 | 前台等待、后台运行期间继续执行命令 |
| T05–T06 | 父子关系、用户与组、会话、进程组和信号权限 |
| T07–T08 | Ctrl+Z、bg、fg、Ctrl+C、后台隔离、执行失败后继续交互及 Shell 退出码 |
| T09–T10 | 空闲时回收；快速退出 30 轮，每轮 8 个作业，核对真实子进程与作业表 |
| T11–T12 | 退出清理运行和暂停作业、文件描述符检查、EOF 清理 |

T08 不直接观测子进程的退出码；T10 检查当前版本有无残留，不替代安全版和无保护版的竞态对照实验。

## 作业登记竞态实验

```sh
make experiment
# 自定义轮数、每轮作业数和登记前延迟（微秒）
make experiment EXPERIMENT_ARGS='--rounds 30 --jobs 32 --delays 0 100 500 1000'
```

`make experiment-bins` 从相同源码构建 `build/tsh-safe` 和 `build/tsh-unsafe`，不覆盖 `./tsh`。
后者仅用于实验：在后台作业 fork 至登记期间解除 SIGCHLD 屏蔽；两版均保留相同的 waitpid 循环。
两组在父进程建立进程组后、写入作业表前施加同样的延迟。0 表示不插入延迟。

默认每个条件独立启动 30 次 Shell，每次提交 16 个 `/bin/true &`，逐轮交替两版的执行顺序。
每轮最多 127 个作业，预留一个槽位验证 Shell 能继续执行命令。脚本按以下顺序核查：

1. 收齐每个作业的 JID 和 PID，保持 stdin 打开，在 `/proc/<pid>/task/<pid>/children` 为空后查询 `jobs`。
2. 将残留条目的 PID 与处理函数中 waitpid 已回收、但当时查不到作业的 PID（`early-reap`）逐个核对。处理函数只写标量，日志由主流程输出。
3. 执行 `/bin/echo alive` 并正常退出。超时、证据不一致或保护版出现残留会使实验失败。

每次运行写入 `experiments/results/<时间戳>/`，包含 `environment.txt`、逐轮日志与 `runs.csv`。
结果目录不纳入 Git，也不会被 `make clean` 删除；交付时请单独保存所引用的完整目录。
幽灵作业比例按残留条目数除以提交数计算，异常轮次则按至少出现一个残留的轮次计数。
人工延迟只用于放大竞态窗口，不能据此估算正常运行时的发生概率。

## 竞态实验统计与绘图

只有绘图需要 uv。`make analyze` 根据 `experiments/plot/uv.lock` 在 `experiments/plot/.venv` 中配置 Matplotlib 环境。
验收测试和竞态实验仍只使用 Python 3 标准库。

```sh
make experiment EXPERIMENT_ARGS='--rounds 30 --jobs 16 --delays 0 100 200 250 275 300 325 350 375 400 425 450 475 500 600 750 1000'
make analyze
# 如需重绘指定批次，将 TIMESTAMP 替换为 make experiment 输出的时间戳：
make analyze RESULTS=experiments/results/TIMESTAMP
```

分析脚本默认读取时间戳最新的实验目录中的 `runs.csv`，检查轮次是否重复、两组轮次是否配对，以及每轮作业数是否一致。
检查通过后，脚本在同一目录生成 `summary.csv`、`registration-race.svg` 和 `registration-race.png`。

左图表示幽灵作业占全部提交作业的比例，右图表示至少出现一个幽灵作业的轮次占总轮次的比例。
各数据点均为实测结果，连线仅用于展示变化趋势，不代表模型预测。

![不同登记延迟下的幽灵作业比例与异常轮次比例](docs/figures/registration-race.svg)

[统计数据](docs/figures/summary.csv)来自实验批次 `20261225-143439-162597`，共测试 17 种登记延迟。
在 300 µs 延迟下，无保护版的 480 个作业中有 62 个幽灵作业（12.92%），分布在 30 轮中的 23 轮（76.67%）。
保护版在全部 8,160 个作业中均未观察到幽灵作业。结果仅反映本机和本次负载下的表现，不能据此推断通用的延迟阈值。
