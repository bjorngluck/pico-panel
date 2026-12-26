# Contributing to this wiki

Docs are Markdown in git under `wiki/`, built with MkDocs Material, published at [pico-panel-docs.hacknow.info](https://pico-panel-docs.hacknow.info/).

Repo rules: [CONTRIBUTING.md](https://github.com/bjorngluck/pico-panel/blob/main/CONTRIBUTING.md).

## Edit flow

1. Edit or add pages under `wiki/`.
2. Register new pages in root `mkdocs.yml` under `nav:`.
3. Preview:

```
pip install -r requirements-docs.txt
mkdocs serve
```

4. Strict check: `mkdocs build --strict`.
5. Commit, push, and open a pull request.
6. The Docs workflow deploys Pages on `main` when `wiki/**` or `mkdocs.yml` change.

## Style

- Short pages, one job each.
- Numbered steps, tables, and code blocks for commands.
- Example hosts: `bridge.example.invalid`, `ha.example.invalid`.
- Example addresses: `192.0.2.x`.
- Example entities: `light.example_1`.
- No live hostnames, addresses, tokens, or real entity names.
- No em dashes.
- Do not invent firmware features that are not in the tree. Mark upcoming phases clearly.

Operator how-to stays in `wiki/`. Engineering contracts stay in `docs/`.
