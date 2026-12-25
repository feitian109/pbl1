"""Run from the project root with make test."""
import os
import pty
import re
import select
import signal
import termios
import time
from pathlib import Path


pid, fd = pty.fork()
if pid == 0:
    attrs = termios.tcgetattr(0)
    attrs[3] &= ~termios.ECHO
    termios.tcsetattr(0, termios.TCSANOW, attrs)
    os.execl('./tsh', './tsh')


def receive(marker=b'tsh> '):
    data = b''
    deadline = time.monotonic() + 3
    while marker not in data:
        remaining = deadline - time.monotonic()
        assert remaining > 0 and select.select([fd], [], [], remaining)[0], data
        data += os.read(fd, 4096)
    return data.replace(b'\r', b'').decode().removesuffix('tsh> ')


def command(line):
    os.write(fd, (line + '\n').encode())
    return receive()


def start_sleep():
    output = command('/bin/sleep 30 &')
    match = re.fullmatch(r'\[1\] (\d+)\n', output)
    assert match, output
    child = int(match[1])
    assert os.getpgid(child) == child
    return child


def main():
    receive()
    assert command('/bin/echo A B') == 'A B\n'
    start = time.monotonic()
    command('/bin/sleep 0.1')
    assert time.monotonic() - start >= 0.09
    assert '/no/such/cmd' in command('/no/such/cmd')
    assert 'usage' in command('bg')
    assert 'invalid' in command('fg abc')
    assert 'no such job' in command('bg %9')

    child = start_sleep()
    assert 'Running' in command('jobs')
    os.write(fd, b'fg %1\n')
    receive(b'/bin/sleep 30')
    os.write(fd, b'\x1a')  # Ctrl+Z
    assert 'Stopped' in receive()
    assert 'Stopped' in command('jobs')
    assert 'Running' in command(f'bg {child}')
    os.write(fd, b'fg %1\n')
    receive(b'/bin/sleep 30')
    os.write(fd, b'\x03')  # Ctrl+C
    receive()
    assert command('jobs') == ''
    assert not Path(f'/proc/{child}').exists()

    for _ in range(30):
        for _ in range(8):
            command('/bin/true &')
        deadline = time.monotonic() + 3
        while command('jobs'):
            assert time.monotonic() < deadline, 'job table did not drain'
            time.sleep(0.01)
        assert not Path(f'/proc/{pid}/task/{pid}/children').read_text().strip()

    child = start_sleep()
    os.write(fd, b'exit\n')
    assert select.select([fd], [], [], 3)[0], 'shell did not exit'
    assert os.waitpid(pid, 0)[1] == 0
    assert not Path(f'/proc/{child}').exists()
    print('PASS: execution, errors, job control, 30 × 8 quick exits, cleanup')


try:
    main()
finally:
    os.close(fd)
    try:
        if os.waitpid(pid, os.WNOHANG)[0] == 0:
            os.kill(pid, signal.SIGKILL)
            os.waitpid(pid, 0)
    except ChildProcessError:
        pass
