from pathlib import Path
from tempfile import TemporaryDirectory

from reference_gate import Catalog, ReferenceConflict


def main():
    with TemporaryDirectory() as work:
        path = Path(work) / 'routes.sqlite3'
        catalog = Catalog(path)
        catalog.put_route('west', 'upstream', 'retry=1')
        catalog.enable_guard()
        catalog = Catalog(path)
        print(f'legacy orphans={catalog.orphans()}')
        try:
            catalog.put_route('east', 'upstream', 'retry=2')
        except ReferenceConflict as exc:
            print(f'new route rejected: {exc}; lookup={catalog.get_route("east")}')
        catalog.add_target('upstream')
        catalog.put_route('east', 'upstream', 'retry=2')
        print(f'after target creation: orphans={catalog.orphans()} east={catalog.get_route("east")}')


if __name__ == '__main__':
    main()
