---
name: Bug report
about: Something does not behave as documented
labels: bug
---

## What happened

## What you expected

## Reproduction

For a protocol issue, please give the actual bytes -- it makes the problem
unambiguous and usually turns straight into a test case.

```python
from picomidi.parser import Parser

list(Parser().feed(bytes([0x90, 0x3C, 0x40])))
```

## Environment

- picomidi version (`python -c "import picomidi; print(picomidi.__version__)"`):
- Python version:
- OS:
- Installed extras (`playback`, `qt`, none):

## Known-broken areas

Please check the capability matrix in the README first. The parser's handling of
running status, system common and system real-time messages is known to be
broken or missing, and is being worked on -- a report there is still welcome,
but it is not news.
