"""Summarize one paired SIGCHLD experiment and render a report figure."""
import argparse
import csv
from pathlib import Path

import matplotlib

matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator, PercentFormatter


VARIANTS = ('safe', 'unsafe')


def summarize(source):
    samples = {}
    delays = set()
    batch_size = None
    rounds = 0
    with source.open(newline='') as file:
        for row in csv.DictReader(file):
            variant = row['variant']
            delay, number, jobs, ghosts = (int(row[key]) for key in
                                           ('delay_us', 'round', 'jobs', 'ghosts'))
            key = (delay, variant, number)
            if variant not in VARIANTS or delay < 0 or number < 1 or not 0 <= ghosts <= jobs:
                raise ValueError(f'invalid trial: {row}')
            if jobs < 1 or batch_size not in (None, jobs):
                raise ValueError('expected a fixed positive batch size')
            if key in samples:
                raise ValueError(f'duplicate trial: {key}')
            samples[key] = ghosts
            batch_size = jobs
            rounds = max(rounds, number)
            delays.add(delay)

    # Unique keys and a full Cartesian product imply paired, contiguous rounds.
    if not samples or len(samples) != len(delays) * len(VARIANTS) * rounds:
        raise ValueError('missing or unpaired trials; select a complete experiment')
    rows = []
    for delay in sorted(delays):
        for variant in VARIANTS:
            counts = [samples[delay, variant, i] for i in range(1, rounds + 1)]
            total = rounds * batch_size
            ghosts = sum(counts)
            affected = sum(count > 0 for count in counts)
            rows.append(dict(delay_us=delay, variant=variant, rounds=rounds, jobs=total,
                             ghosts=ghosts, ghost_pct=100 * ghosts / total,
                             affected_rounds=affected, affected_pct=100 * affected / rounds))
    return rows


def render(rows, directory):
    ink, muted = '#142e43', '#506579'
    styles = {
        'safe': ('Protected', '#007d73', 'o', '-'),
        'unsafe': ('Unprotected', '#c54821', 'D', '--'),
    }
    fig, axes = plt.subplots(1, 2, figsize=(11, 5.15))
    fig.subplots_adjust(left=.075, right=.975, top=.71, bottom=.23, wspace=.24)
    fig.text(.075, .91, 'SIGCHLD and the job registration race', size=19, weight='bold', color=ink)
    first = rows[0]
    fig.text(.075, .845, f"{first['rounds']} rounds per condition  /  "
             f"{first['jobs'] // first['rounds']} jobs per round  /  "
             f"{sum(row['jobs'] for row in rows):,} jobs total", size=10, color=muted)

    metrics = [('ghost_pct', 'A    Ghost jobs', 'Share of submitted jobs'),
               ('affected_pct', 'B    Affected rounds', 'Share of rounds with at least one ghost')]
    for ax, (key, title, subtitle) in zip(axes, metrics):
        ax.set_title(title, loc='left', color=ink, weight='bold', fontsize=12, pad=21)
        ax.text(0, 1.03, subtitle, transform=ax.transAxes, color=muted, size=9)
        for variant, (label, color, marker, line) in styles.items():
            group = [r for r in rows if r['variant'] == variant]
            ax.plot([r['delay_us'] for r in group], [r[key] for r in group],
                    label=label, color=color, marker=marker, linestyle=line, linewidth=2,
                    markersize=6 if variant == 'safe' else 4, markerfacecolor='white',
                    markeredgewidth=1.4)
        ax.set_ylim(-5, 105)
        ax.set_yticks(range(0, 101, 25))
        ax.yaxis.set_major_formatter(PercentFormatter(100, decimals=0))
        if len(rows) == 2:
            ax.set_xticks([first['delay_us']])
        else:
            ax.xaxis.set_major_locator(MaxNLocator(nbins=6, integer=True, min_n_ticks=1))
        ax.set_xlabel('Requested registration delay (µs)', color=ink, labelpad=9)
        ax.tick_params(colors=muted, length=0, pad=6, labelsize=9)
        ax.spines[:].set_visible(False)
        ax.grid(axis='y', color='#dce4eb')
        ax.set_axisbelow(True)
    fig.legend(*axes[0].get_legend_handles_labels(), loc='upper right',
               bbox_to_anchor=(.98, .96), frameon=False, labelcolor=ink, ncol=2)
    fig.text(.075, .045, 'Both variants use the same delay. Only the SIGCHLD mask during '
             'background registration differs.', color=muted, size=9)
    for extension in ('svg', 'png'):
        fig.savefig(directory / f'registration-race.{extension}', dpi=180)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path, nargs='?', help='experiment directory (default: latest)')
    parser.add_argument('--output-dir', type=Path, help='write derived files outside the source data')
    args = parser.parse_args()
    directory = args.directory
    if directory is None:
        latest = max(Path('experiments/results').glob('*/runs.csv'), default=None)
        if latest is None:
            parser.error('no runs.csv found; run make experiment first')
        directory = latest.parent
    try:
        rows = summarize(directory / 'runs.csv')
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.error(str(error))
    output = args.output_dir or directory
    output.mkdir(parents=True, exist_ok=True)
    with (output / 'summary.csv').open('w', newline='') as file:
        writer = csv.DictWriter(file, fieldnames=rows[0].keys(), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    render(rows, output)
    print(f'{output}: summary.csv, registration-race.svg, registration-race.png')


if __name__ == '__main__':
    main()
