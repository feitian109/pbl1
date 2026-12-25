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
