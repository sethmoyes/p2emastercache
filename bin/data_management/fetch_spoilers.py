#!/usr/bin/env python3
"""
Build etc/spoilers.json: the items and spells the Archives of Nethys marks as
spoilers for this campaign's adventure path, so restocks can leave them out.
One request to AoN's public search index; run it by hand to refresh.

    python3 bin/data_management/fetch_spoilers.py
"""

import json
import os
import sys
import time

import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from avtools.data import etc_path  # noqa: E402
from bin.data_management.fetch_item_details import INDEX, ascii_text  # noqa: E402

ADVENTURE = 'Abomination Vaults'
ITEM_CATEGORIES = ['equipment', 'weapon', 'armor', 'shield']


def fetch():
    body = {'size': 1000, '_source': ['name', 'category'],
            'query': {'bool': {'filter': [{'terms': {'category': ITEM_CATEGORIES + ['spell']}},
                                          {'term': {'spoilers.keyword': ADVENTURE}}]}}}
    response = requests.post(INDEX, json=body, timeout=60)
    response.raise_for_status()
    return [hit['_source'] for hit in response.json()['hits']['hits']]


def main():
    print(f'Reading the Archives of Nethys search index for {ADVENTURE} spoilers...')
    docs = fetch()
    out = {
        '_about': f'Items and spells AoN marks as {ADVENTURE} spoilers; built by '
                  'bin/data_management/fetch_spoilers.py. Restocks leave them out unless the GM '
                  'turns off "Leave out spoilers".',
        '_fetched': time.strftime('%Y-%m-%d'),
        'adventure': ADVENTURE,
        'items': sorted({ascii_text(d['name']) for d in docs if d['category'] in ITEM_CATEGORIES}),
        'spells': sorted({ascii_text(d['name']) for d in docs if d['category'] == 'spell'}),
    }
    path = etc_path('spoilers.json')
    with open(path + '.tmp', 'w', encoding='ascii') as f:
        json.dump(out, f, indent=1)
        f.write('\n')
    os.replace(path + '.tmp', path)
    print(f"OK {len(out['items'])} items, {len(out['spells'])} spells -> {path}")


if __name__ == '__main__':
    main()
