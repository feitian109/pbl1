"""Compare SIGCHLD registration masks using only Python 3 and Linux /proc."""
import argparse
import csv
import os
import platform
import re
import select
import subprocess
import time
from datetime import datetime
from pathlib import Path


VARIANTS = ('safe', 'unsafe')


def trial(variant, count, delay, log):
    env = dict(os.environ, TSH_DELAY_US=str(delay))
    with subprocess.Popen([f'build/tsh-{variant}'], env=env, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT) as shell:
        pid = shell.pid
        children = Path(f'/proc/{pid}/task/{pid}/children')
        log.write(f'shell={pid} jobs={count} delay_us={delay} variant={variant}\n')
        try:
            # Keep stdin open: EOF would trigger cleanup before measurement.
            shell.stdin.write(b'/bin/true &\n' * count)
            shell.stdin.flush()
            deadline = time.monotonic() + 5 + count * delay / 1_000_000
            output = b''
            while output.count(b'\n') < count:
                remaining = deadline - time.monotonic()
                if remaining <= 0 or not select.select([shell.stdout], [], [], remaining)[0]:
                    raise TimeoutError('waiting for registration messages')
                chunk = os.read(shell.stdout.fileno(), 8192)
                if not chunk:
                    raise RuntimeError('unexpected EOF')
                log.write(chunk.decode())
                output += chunk
            registered = set()
            for line in output.splitlines():
                match = re.fullmatch(rb'\[(\d+)\] (\d+)', line)
                if not match:
                    raise RuntimeError(f'unexpected launch output: {line!r}')
                registered.add(match.groups())
            if len(registered) != count:
                raise RuntimeError('incomplete launch batch')

            # Empty children includes no zombies. Query jobs only after this barrier.
            while True:
                live = children.read_text().split()
                if not live:
                    break
                if time.monotonic() >= deadline:
                    raise TimeoutError(f'unreaped children: {live}')
                time.sleep(0.001)
            log.write(f'children={live}\n> jobs\n> /bin/echo alive\n> exit\n')
            result, _ = shell.communicate(b'jobs\n/bin/echo alive\nexit\n', timeout=5)
            log.write(result.decode())
            lines = result.splitlines()
            if shell.returncode != 0 or not lines or lines[-1] != b'alive':
                raise RuntimeError('shell did not recover and exit normally')
            ghosts = set()
            early = []
            for line in lines[:-1]:
                event = re.fullmatch(rb'early-reap (\d+)', line)
                if event:
                    early.append(event[1])
                    continue
                match = re.fullmatch(rb'\[(\d+)\] (\d+) Running +/bin/true &', line)
                if not match or match.groups() not in registered or match.groups() in ghosts:
                    raise RuntimeError(f'unexpected jobs row: {line!r}')
                ghosts.add(match.groups())
            if sorted(early) != sorted(child for _, child in ghosts):
                raise RuntimeError('early waitpid events disagree with ghost PIDs')
            return len(ghosts)
        except BaseException as exc:
            log.write(f'ERROR: {exc!r}\n')
            shell.kill()
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rounds', type=int, default=30)
    parser.add_argument('--jobs', type=int, default=16)
    parser.add_argument('--delays', type=int, nargs='+', default=[0, 1000])
    args = parser.parse_args()
    if args.rounds < 1 or not 1 <= args.jobs < 128:
        parser.error('require rounds >= 1 and jobs 1..127 (reserve one slot for echo)')
    if len(set(args.delays)) != len(args.delays) or not all(0 <= d < 1000000 for d in args.delays):
        parser.error('delays must be unique and in 0..999999 microseconds')

    directory = Path('experiments/results') / datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    directory.mkdir(parents=True)
    print(f'Results: {directory}', flush=True)
    (directory / 'environment.txt').write_text(
        f'{platform.platform()}\nPython {platform.python_version()}\n{args}\n')
    safe_failures = 0
    with (directory / 'runs.csv').open('w', newline='') as file:
        writer = csv.writer(file)
        writer.writerow(['variant', 'delay_us', 'round', 'jobs', 'ghosts', 'log'])
        for delay in args.delays:
            samples = {name: [] for name in VARIANTS}
            for number in range(1, args.rounds + 1):
                # Reverse order on alternate rounds to limit ordering bias.
                for name in (VARIANTS if number % 2 else VARIANTS[::-1]):
                    path = directory / f'{name}_{delay}us_{number:03d}.log'
                    with path.open('w') as log:
                        ghosts = trial(name, args.jobs, delay, log)
                    samples[name].append(ghosts)
                    writer.writerow([name, delay, number, args.jobs, ghosts, path.name])
                    file.flush()
            total = args.rounds * args.jobs
            for name, values in samples.items():
                ghosts = sum(values)
                failed = sum(value > 0 for value in values)
                print(f'{delay:6} us {name:6} ghosts={ghosts}/{total} ({ghosts/total:.2%}) '
                      f'rounds_with_ghosts={failed}/{args.rounds}')
            safe_failures += sum(samples['safe'])
    if safe_failures:
        raise SystemExit('unexpected ghosts in protected version; inspect the logs')


if __name__ == '__main__':
    main()
