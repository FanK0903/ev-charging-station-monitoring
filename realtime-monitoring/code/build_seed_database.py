"""Build a compact monitoring seed from the adjacent data-integration database."""
import argparse
from pathlib import Path
import shutil
import tempfile

from storage import EventStore

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT.parent / 'data-integration/03_augmentation_matching_database/comp5339_assignment1.duckdb'
DESTINATION = ROOT / 'outputs/database/comp5339_assignment2.duckdb'


def build_seed(source=SOURCE, destination=DESTINATION):
    source, destination = Path(source), Path(destination)
    if not source.is_file():
        raise FileNotFoundError(f'Data-integration database not found: {source}')
    if destination.exists():
        raise FileExistsError(f'Seed already exists; choose a new --output path: {destination}')
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as temporary:
        candidate = Path(temporary) / 'seed.duckdb'
        shutil.copy2(source, candidate)
        store = EventStore(candidate)
        try:
            store.migrate()
            count = store.connection.execute('SELECT count(*) FROM chargers').fetchone()[0]
            if count == 0:
                raise ValueError('Source contains no chargers')
            if store.connection.execute('SELECT count(*) FROM event_facts').fetchone()[0]:
                raise ValueError('Source is not a clean data-integration database')
            store.connection.execute('CHECKPOINT')
        finally:
            store.close()
        # Exclusive creation keeps existing seeds and running databases untouched.
        with candidate.open('rb') as original, destination.open('xb') as output:
            shutil.copyfileobj(original, output)
    print(f'Created {destination} with {count} chargers and empty event tables')
    return destination


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=SOURCE)
    parser.add_argument('--output', type=Path, default=DESTINATION)
    arguments = parser.parse_args()
    build_seed(arguments.source, arguments.output)
