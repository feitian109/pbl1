"""Run the P03 script in a clean directory and record PTY input/output."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

from acceptance import Shell


class Demo(Shell):
    def receive(self, marker=b'tsh> '):
        output = super().receive(marker)
        print(output + marker.decode(), end='', flush=True)
        return output

    def command(self, line):
        print(line, flush=True)
        return super().command(line)

    def control(self, key, label):
        print('fg %1', flush=True)
        os.write(self.fd, b'fg %1\n')
        self.receive(b'/bin/sleep 30\n')
        print(label, flush=True)
        os.write(self.fd, key)
        return self.receive()

    def runTest(self):
        self.assertEqual(self.command('/bin/echo A B'), 'A B\n')
        start = time.monotonic()
        self.assertEqual(self.command('/bin/sleep 2'), '')
        elapsed = time.monotonic() - start
        self.assertGreaterEqual(elapsed, 1.95)
        pid = self.sleep_job()
        self.assertIn(f'[1] {pid} Running', self.command('jobs'))
        self.assertIn('Stopped', self.control(b'\x1a', '^Z'))
        self.assertIn(f'[1] {pid} Stopped', self.command('jobs'))
        self.assertIn('Running', self.command('bg %1'))
        self.control(b'\x03', '^C')
        self.assertEqual(self.command('jobs'), '')
        self.assertEqual(self.command('/bin/echo alive'), 'alive\n')
        print('exit', flush=True)
        self.exit_shell()
        print(f'PASS: /bin/sleep 2 elapsed = {elapsed:.3f} s; shell exit = 0')


def main():
    with tempfile.TemporaryDirectory() as directory:
        shutil.copytree('src', Path(directory, 'src'))
        shutil.copy('Makefile', directory)
        root = Path.cwd()
        try:
            os.chdir(directory)
            print('$ make', flush=True)
            subprocess.run(['make', '--no-print-directory'], check=True, timeout=60)
            print('$ ./tsh', flush=True)
            demo = Demo()
            try:
                demo.setUp()
                demo.runTest()
            finally:
                demo.doCleanups()
        finally:
            os.chdir(root)


if __name__ == '__main__':
    main()
