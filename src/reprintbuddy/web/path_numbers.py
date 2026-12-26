"""Numbers in a path (`{id:int}`): bounded, for every page.

Imported by `reprintbuddy.web.routes`, so the rule is there before the first page is written: FastAPI builds the
path rule of a route at that moment. Root (p792): `app.py` registered it after importing the pages; that worked as
long as `include_router` built every rule again, newer FastAPI keeps the first one (seen with 0.168.5), and a number
of 5000 digits in a path gave a 500 instead of a 404. Rejected: an upper limit for FastAPI, it only puts it off.
Test: tests/web/test_long_numbers.py.
"""

from __future__ import annotations

from starlette.convertors import Convertor, register_url_convertor


class BoundedInt(Convertor[int]):
    """`{id:int}` in a path: at most 18 digits. Longer numbers name nothing that exists (404),
    instead of raising in `int()` (above 4300 digits) or in SQLite (from 2**63)."""

    regex = "[0-9]{1,18}"

    def convert(self, value: str) -> int:
        return int(value)

    def to_string(self, value: int) -> str:
        return str(int(value))


register_url_convertor("int", BoundedInt())
