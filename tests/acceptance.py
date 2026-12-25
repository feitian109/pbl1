"""Linux acceptance tests. Run from the project root with make test."""
import os
import pty
import re
import select
import shutil
import signal
import subprocess
import tempfile
import termios
import time
import unittest
from pathlib import Path


def eventually(predicate, description):
    deadline = time.monotonic() + 3
    while not predicate():
        if time.monotonic() >= deadline:
            raise AssertionError(f'timed out: {description}')
        time.sleep(0.01)


def status(pid):
    lines = Path(f'/proc/{pid}/status').read_text().splitlines()
    return {key: values.split() for key, values in (line.split(':', 1) for line in lines)}


class Build(unittest.TestCase):
    def test_T01_clean_build(self):
        with tempfile.TemporaryDirectory() as directory:
            shutil.copytree('src', Path(directory, 'src'))
            shutil.copy('Makefile', directory)
            subprocess.run(['make', '-s'], cwd=directory, check=True, timeout=60)
            self.assertTrue(os.access(Path(directory, 'tsh'), os.X_OK))


class Shell(unittest.TestCase):
    def setUp(self):
        self.pid, self.fd = pty.fork()
        if self.pid == 0:
            try:
                attrs = termios.tcgetattr(0)
                attrs[3] &= ~termios.ECHO
                termios.tcsetattr(0, termios.TCSANOW, attrs)
                os.execl('./tsh', './tsh')
            finally:
                os._exit(127)
        self.reaped = False
        self.buffer = b''
        self.children = Path(f'/proc/{self.pid}/task/{self.pid}/children')
        self.addCleanup(self.close_shell)
        self.receive()

    def tearDown(self):
        if not self.reaped:
            self.exit_shell()

    def close_shell(self):
        try:
            if not self.reaped and not os.waitpid(self.pid, os.WNOHANG)[0]:
                # If an assertion failed mid-command, also stop outstanding jobs.
                for child in self.children.read_text().split():
                    try:
                        os.kill(int(child), signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                os.kill(self.pid, signal.SIGKILL)
                os.waitpid(self.pid, 0)
        finally:
            os.close(self.fd)

    def receive(self, marker=b'tsh> '):
        deadline = time.monotonic() + 3
        while marker not in self.buffer:
            remaining = deadline - time.monotonic()
            if remaining <= 0 or not select.select([self.fd], [], [], remaining)[0]:
                self.fail(f'waiting for {marker!r}, received {self.buffer!r}')
            chunk = os.read(self.fd, 4096)
            self.assertTrue(chunk, 'unexpected EOF')
            self.buffer += chunk.replace(b'\r', b'')
        output, _, self.buffer = self.buffer.partition(marker)
        return output.decode()

    def command(self, line):
        os.write(self.fd, (line + '\n').encode())
        return self.receive()

    def sleep_job(self, jid=1):
        output = self.command('/bin/sleep 30 &')
        match = re.fullmatch(rf'\[{jid}\] (\d+)\n', output)
        self.assertIsNotNone(match, output)
        child = int(match[1])
        eventually(lambda: status(child)['Name'] == ['sleep'], f'exec sleep {child}')
        return child

    def foreground_key(self, key):
        os.write(self.fd, b'fg %1\n')
        self.receive(b'/bin/sleep 30\n')
        os.write(self.fd, key)
        return self.receive()

    def exit_shell(self, data=b'exit\n'):
        os.write(self.fd, data)

        def exited():
            pid, code = os.waitpid(self.pid, os.WNOHANG)
            self.reaped = bool(pid)
            if self.reaped:
                self.assertEqual(os.waitstatus_to_exitcode(code), 0)
            return self.reaped

        eventually(exited, 'shell exit')

    def test_T02_startup_and_input(self):
        self.assertEqual(self.command('   '), '')
        self.assertEqual(self.command('/bin/echo A B'), 'A B\n')
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ('first', 'second'):
                (root / name).mkdir()
                tool = root / name / 'probe'
                tool.write_text(f'#!/bin/sh\necho {name} "$1"\n')
                tool.chmod(0o755)
            result = subprocess.run(
                [Path('tsh').resolve()], cwd=root, text=True, timeout=3, check=True,
                env={**os.environ, 'PATH': 'first:second'},
                input='probe A\n./second/probe B\n', capture_output=True,
            )
            self.assertEqual(result.stdout, 'first A\nsecond B\n', result.stderr)
        for line, message in [('bg', 'usage'), ('fg abc', 'invalid'), ('bg %9', 'no such job')]:
            self.assertIn(message, self.command(line))

    def test_T03_foreground_wait(self):
        start = time.monotonic()
        self.assertEqual(self.command('/bin/sleep 0.1'), '')
        self.assertGreaterEqual(time.monotonic() - start, 0.09)
        self.assertEqual(self.command('jobs'), '')

    def test_T04_background(self):
        child = self.sleep_job()
        self.assertEqual(self.command('/bin/echo ready'), 'ready\n')
        self.assertIn(f'[1] {child} Running', self.command('jobs'))

    def test_T05_identity(self):
        info = status(self.sleep_job())
        self.assertEqual(info['PPid'], [str(self.pid)])
        self.assertEqual(info['Uid'][:2], [str(os.getuid()), str(os.geteuid())])
        self.assertEqual(info['Gid'][:2], [str(os.getgid()), str(os.getegid())])

    def test_T06_session_and_permissions(self):
        child = self.sleep_job()
        self.assertEqual(os.getsid(child), os.getsid(self.pid))
        self.assertEqual(os.getpgid(child), child)
        self.assertEqual(os.tcgetpgrp(self.fd), os.getpgid(self.pid))
        self.assertNotEqual(os.getpgid(child), os.getpgid(self.pid))
        os.killpg(child, 0)  # permission check without delivering a signal

    def test_T07_stop_resume_and_interrupt(self):
        child = self.sleep_job()
        other = self.sleep_job(2)
        self.assertIn('Stopped', self.foreground_key(b'\x1a'))
        self.assertEqual(status(child)['State'][0], 'T')
        self.assertIn(f'[1] {child} Stopped', self.command('jobs'))
        self.assertIn('Running', self.command(f'bg {child}'))
        eventually(lambda: status(child)['State'][0] in ('S', 'R'), 'SIGCONT')
        self.foreground_key(b'\x03')
        self.assertFalse(Path(f'/proc/{child}').exists())
        self.assertIn(f'[2] {other} Running', self.command('jobs'))
        self.assertIn(status(other)['State'][0], ('R', 'S'))

    def test_T08_exec_failure_and_shell_exit_code(self):
        self.assertIn('/no/such/cmd', self.command('/no/such/cmd'))
        self.assertEqual(self.command('/bin/echo alive'), 'alive\n')
        self.exit_shell(b'quit\n')

        # Observe actual waitpid results, not just diagnostics or the shell's exit code.
        subprocess.run(['make', '-s', 'build/tsh-observe'], check=True, timeout=60)
        with tempfile.TemporaryDirectory() as directory:
            blocked = Path(directory, 'blocked')
            blocked.write_text('not executable\n')
            blocked.chmod(0o600)
            result = subprocess.run(
                [Path('build/tsh-observe').resolve()], cwd=directory,
                input=b'./missing\n./blocked\n/bin/true\nquit\n',
                capture_output=True, timeout=5, check=True,
            )
            self.assertEqual(list(result.stdout), [127, 126, 0], result.stderr)
            print(f'T08 waitpid: missing, non-executable, true = {list(result.stdout)}')

    def test_T09_idle_reaping(self):
        child = self.sleep_job()
        os.kill(child, signal.SIGTERM)
        eventually(lambda: not self.children.read_text().strip(), 'reap while idle')
        self.assertEqual(self.command('jobs'), '')

    def test_T10_registration_30_batches(self):
        for batch in range(30):
            with self.subTest(batch=batch + 1):
                for _ in range(8):
                    self.assertRegex(self.command('/bin/true &'), r'^\[\d+\] \d+\n$')
                eventually(lambda: not self.children.read_text().strip(), 'reap batch')
                self.assertEqual(self.command('jobs'), '')

    def test_T11_exit_cleanup(self):
        children = [self.sleep_job(), self.sleep_job(2)]
        self.foreground_key(b'\x1a')
        self.exit_shell()
        for child in children:
            self.assertFalse(Path(f'/proc/{child}').exists())

    def test_T12_resource_cleanup(self):
        descriptors = Path(f'/proc/{self.pid}/fd')
        before = set(descriptors.iterdir())
        for _ in range(10):
            self.assertEqual(self.command('/bin/true'), '')
        self.assertEqual(set(descriptors.iterdir()), before)
        child = self.sleep_job()
        self.exit_shell(b'\x04')  # EOF
        self.assertFalse(Path(f'/proc/{child}').exists())


if __name__ == '__main__':
    unittest.main(verbosity=2)
