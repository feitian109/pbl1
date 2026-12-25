# 自动化验收

在仓库根目录执行以下命令：

```sh
make test
# 已构建时也可只运行一项，例如：
python3 tests/acceptance.py Shell.test_T07_stop_resume_and_interrupt
```

测试使用 Python 3.9+ 标准库、Linux 伪终端与 /proc，不需要虚拟环境或第三方包。
`make test` 将本次结果写入 `build/acceptance.log`，再次运行会覆盖，`make clean` 会删除该日志。

[acceptance.py](acceptance.py) 使用 unittest。T01 在临时目录构建，其余测试各自启动独立 Shell，
通过伪终端发送命令和控制键，并结合内核进程信息核查结果。

| 编号 | 验收内容 |
| --- | --- |
| T01 | 仅复制 Makefile 和 src/，验证可以从零生成可执行文件 |
| T02 | 提示符、空白输入、参数、PATH 优先级、显式路径和错误提示 |
| T03 | 前台等待时间与作业删除 |
| T04 | 后台作业运行时仍可执行新命令 |
| T05 | 子进程 PPID、实际与有效 UID/GID |
| T06 | 会话、进程组、终端前台身份与信号权限 |
| T07 | Ctrl+Z、bg、fg、Ctrl+C、状态转换与后台作业隔离 |
| T08 | 执行失败后继续交互，核查 Shell 退出码及子进程 127、126、0 |
| T09 | 空闲时收到 SIGCHLD 并回收已终止的子进程 |
| T10 | 快速退出 30 轮，每轮 8 个后台作业，核对 /proc 与 jobs |
| T11 | exit 清理运行和暂停的作业 |
| T12 | 检查文件描述符集合，验证 EOF 清理 |

## 验收记录与演示

- [T01–T12 验收结果](evidence/acceptance.log)：通过 `make clean && make && make test` 生成，归档自 `build/acceptance.log`。
- [P03 终端记录](evidence/demo.log)：运行 `make demo` 复现。[演示脚本](demo.py) 在临时目录只复制源码和 Makefile，构建后通过伪终端执行课程剧本。时间和 PID 每次运行会变化。
- 伪终端关闭输入回显，脚本将发送的命令和控制键（^Z、^C）标在实测输出之间；末行是脚本计时和退出检查。常规运行不会覆盖归档。

## T08 的观测方法

正式版测试先检查无效路径报错、后续命令可执行和 Shell 自身退出码。仅检查这三项无法判断子进程是否以正确的状态退出。

因此 T08 还会把同一批正式版目标文件与[观测代码](observe_wait.cpp)链接成 `build/tsh-observe`。
GNU ld 的 `--wrap=waitpid` 让观测代码先调用真实 waitpid，再用 write 输出已正常退出的子进程状态码。
探针按前台顺序执行不存在的路径、不可执行文件和 /bin/true，分别断言 127、126、0。正式版和两个竞态实验版都不链接探针。

T10 检查当前版本有无残留，不替代安全版和无保护版的竞态对照实验。

若验收失败，先查 `build/acceptance.log` 中的测试名称及异常，再单独运行对应测试。
对照 `/proc/<pid>/status`、`jobs` 和提示符返回时机，区分进程状态错误与显示问题。
