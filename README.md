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

- 外部命令按给定路径执行，不搜索 PATH。按空白分词，支持末尾 &，不支持引号、管道和重定向。
- 最多 128 个作业，每个作业一个直接子进程，PID 等于 PGID。
- Shell 保持终端前台身份，向前台作业组转发 SIGINT 和 SIGTSTP，不做终端交接。需要直接读取终端的程序可能因 SIGTTIN 暂停。
- 主流程在 fork 前屏蔽 SIGCHLD、SIGINT 和 SIGTSTP，登记后才允许处理信号。前台用 sigsuspend 原子解除屏蔽并等待；后台直接返回。
- SIGCHLD 处理函数循环 waitpid，只更新固定表的 sig_atomic_t 字段。命令字符串和输出由主流程处理。

## 验证

`make test` 使用 Python 3 标准库，通过伪终端验证交互、信号控制、快速退出与清理。
`make clean` 删除构建产物。冒烟测试不替代课程完整验收与竞态对照实验。
