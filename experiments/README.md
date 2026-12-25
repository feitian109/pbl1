# 作业登记竞态实验

研究问题：若子进程在作业登记前退出并被回收，作业表是否会留下已经不存在的进程？
所有命令均在仓库根目录执行。

## 先选择复现方式

- **复核已有数据**：运行 `make analyze-baseline`。从[正式基准](baseline/README.md)读取逐轮记录，在 `build/baseline/` 生成统计表和图片，并用 `cmp` 比对归档统计表。无需重新采集数据。
- **独立重跑实验**：按下文运行 `make experiment` 和 `make analyze`。调度和负载会影响数值，不要求逐项等于归档结果。

## 重新采集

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

只有绘图需要 uv。`make analyze` 根据 `experiments/analysis/uv.lock` 在 `experiments/analysis/.venv` 中配置 Matplotlib 环境。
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

![不同登记延迟下的幽灵作业比例与异常轮次比例](../docs/figures/registration-race.svg)

[统计数据](baseline/summary.csv)来自实验批次 `20261225-143439-162597`，共测试 17 种登记延迟。
在 300 µs 延迟下，无保护版的 480 个作业中有 62 个幽灵作业（12.92%），分布在 30 轮中的 23 轮（76.67%）。
保护版在全部 8,160 个作业中均未观察到幽灵作业。结果仅反映本机和本次负载下的表现，不能据此推断通用的延迟阈值。

## 数据字段

- `runs.csv`：每行对应一轮，记录版本、请求延迟（µs）、轮次、作业数、幽灵作业数和日志文件名。
- `summary.csv`：按延迟和版本汇总。比例字段 `ghost_pct` 与 `affected_pct` 使用 0–100 的百分数。
- 日志中的 `early-reap` 是处理函数记录、随后由主流程打印的 PID，不是该行输出时才执行的回收。
