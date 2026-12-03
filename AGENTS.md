# AyuGram ChatGPT Bridge

- Keep the installable source self-contained in `plugins/ayugram_chatgpt.plugin` and preserve `__id__` for updates.
- Check used SDK and Java entry points against published docs, SDK stubs, or client source. Record Android runtime checks separately from CPython mocks.
- Process only user-selected content. Preserve the editable consent step for all outbound actions and honor restrictions in the source chat. Do not log prompts or use real chat content in fixtures.
- When changing plugin bytes for a release, update SemVer and regenerate the index with `python build_index.py`. Run `python build_index.py --check` and `python -m unittest discover -s tests -v`.
- Submit changes through feature branches and pull requests. Confirm behavior on a supported Android build before claiming compatibility.
