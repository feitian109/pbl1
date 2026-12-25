# 正式实验基准

批次 `20261225-143439-162597`，采集于源码拆分前。共 17 个延迟设置 × 2 个版本 × 30 轮，每轮 16 个作业。
这里保存报告引用的固定数据，日常重跑请使用 `experiments/results/`，不要覆盖本目录。

| 文件 | 内容 |
| --- | --- |
| [environment.txt](environment.txt) | 采集时的系统、Python 版本和实验参数 |
| [runs.csv](runs.csv) | 1,020 条逐轮记录，仅将原 CSV 的换行符统一为 LF |
| [summary.csv](summary.csv) | 34 个对照条件的汇总数据 |
| [logs.tar.gz](logs.tar.gz) | 按 runs.csv 的 log 列命名的 1,020 份原始日志 |

在仓库根目录复核：

```sh
make analyze-baseline
# 直接查看未保护版、300 µs 延迟下的第一轮原始记录
tar -xOzf experiments/baseline/logs.tar.gz unsafe_300us_001.log
```

复绘结果在 `build/baseline/`。统计表按字节比对，图像可能因渲染环境或 SVG 元数据而不同。
[实验设计与完整采集命令](../README.md) · [报告用图](../../docs/figures/registration-race.svg)
