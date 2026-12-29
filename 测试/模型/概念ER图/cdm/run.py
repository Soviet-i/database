from argparse import ArgumentParser
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
MODEL_NAME = '教务系统概念模型.cdm'


def main():
    parser = ArgumentParser(description='Rebuild the global-concept CDM with native notation.')
    parser.add_argument('--recompute-layout', action='store_true',
                        help='Search the original position and routing candidates again.')
    parser.add_argument('--output', type=Path, default=HERE.parent / 'reproduced',
                        help='Directory for the rebuilt model.')
    options = parser.parse_args()
    destination = options.output.resolve()
    target = destination / MODEL_NAME
    if target.exists():
        parser.error('Select an output directory without an existing build file.')

    environment = {**os.environ, 'PYTHONUTF8': '1', 'PYTHONDONTWRITEBYTECODE': '1'}
    with tempfile.TemporaryDirectory(prefix='edu-er-layout-') as work:
        scratch = Path(work)
        environment['NUMBA_CACHE_DIR'] = str(scratch / 'numba-cache')

        def run(filename, *extra):
            subprocess.run([sys.executable, str(HERE / filename), work, *extra],
                           env=environment, check=True)

        if options.recompute_layout:
            run('layout_attributes.py')
        else:
            shutil.copyfile(HERE / 'inputs' / 'selected-layout.json', scratch / 'chosen.json')
        run('compile_model.py')
        run('global_view.py')
        run('verify_attributes.py')
        destination.mkdir(parents=True, exist_ok=True)
        with (scratch / 'global-draft.cdm').open('rb') as infile, target.open('xb') as outfile:
            shutil.copyfileobj(infile, outfile)
        shutil.copyfile(scratch / 'chosen.json', destination / 'chosen.json')
        print(target)


if __name__ == '__main__':
    main()
