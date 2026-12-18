#!/usr/bin/env python3
"""Write one grandmotherly text message to entry.txt.

The joke is kept as plain data and checked before anything touches disk,
so a bad edit fails loudly instead of producing a malformed entry.
Only the Python standard library is used.
"""

import hashlib
import os
import stat
import sys
import tempfile
from pathlib import Path

# The winning line: a birthday-money hiding place, a page number for
# specificity, and a gentle guilt-trip as the punchline.
LINE = (
    "Honey, I put your birthday money in the Bible, page 316. "
    "If you never find it, that's between you and Jesus."
)

MAX_CHARS = 120
ENTRY_NAME = "entry.txt"


def check_line(text):
    """Return text unchanged if it is a legal single line, else raise."""
    if not isinstance(text, str):
        raise TypeError("entry must be a string")
    if not 1 <= len(text) <= MAX_CHARS:
        raise ValueError(
            f"entry must be 1..{MAX_CHARS} characters, got {len(text)}"
        )
    if text != text.strip():
        raise ValueError("entry must not have leading or trailing whitespace")
    for ch in text:
        code = ord(ch)
        if code < 0x20 or code == 0x7F:
            raise ValueError(f"entry contains a control character: U+{code:04X}")
        # Invisible characters (zero-width joiners, a byte-order mark,
        # non-breaking spaces) would make the counted length disagree
        # with what a reader sees, so they are not allowed either.
        if code in (0x00A0, 0x200B, 0x200C, 0x200D, 0xFEFF):
            raise ValueError(f"entry contains an invisible character: U+{code:04X}")
    # Encoding here proves the line can be written as UTF-8 later.
    text.encode("utf-8")
    return text


def destination_dir():
    """MAKEFUN_OUTPUT_DIR wins when set; otherwise the grader's /output."""
    override = os.environ.get("MAKEFUN_OUTPUT_DIR")
    return Path(override) if override else Path("/output")


def write_entry(folder, text=LINE):
    """Write text plus a newline to folder/entry.txt, atomically.

    A temporary file in the same folder is filled, made world-readable,
    and then renamed over the target, so readers never see a half-written
    file and reruns land on exactly the same bytes.
    """
    check_line(text)
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    payload = (text + "\n").encode("utf-8")

    fd, tmp_name = tempfile.mkstemp(
        dir=str(folder), prefix=".entry-", suffix=".tmp"
    )
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        # mkstemp creates 0600 files; the grader runs as another user,
        # so widen the mode before the rename, not after.
        os.chmod(tmp_path, 0o644)
        os.replace(tmp_path, folder / ENTRY_NAME)
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise
    return folder / ENTRY_NAME


def expect_rejected(text, label):
    try:
        check_line(text)
    except (TypeError, ValueError):
        print(f"PASS rejects {label}")
        return
    raise AssertionError(f"check_line accepted {label}: {text!r}")


def run_self_test():
    # Boundary lengths: shortest and longest legal lines pass.
    assert check_line("x") == "x"
    print("PASS accepts a 1-character line")
    longest = "g" * MAX_CHARS
    assert check_line(longest) == longest
    print("PASS accepts a 120-character line")

    # Just past the limit, embedded breaks, and padded text all fail.
    expect_rejected("g" * (MAX_CHARS + 1), "a 121-character line")
    expect_rejected("first\nsecond", "a line containing a newline")
    expect_rejected(" padded at the front", "leading whitespace")
    expect_rejected("padded at the back ", "trailing whitespace")
    expect_rejected("", "an empty line")
    expect_rejected("tab\tinside", "a control character")
    expect_rejected("zero\u200bwidth", "a zero-width character")
    expect_rejected("non\u00a0breaking", "a non-breaking space")

    # The shipped line itself is legal and within budget.
    check_line(LINE)
    print(f"PASS shipped line is valid ({len(LINE)} characters)")

    with tempfile.TemporaryDirectory() as scratch:
        target = write_entry(scratch)
        first = target.read_bytes()
        mode = stat.S_IMODE(target.stat().st_mode)
        assert mode == 0o644, f"expected mode 0644, got {mode:04o}"
        print("PASS output mode is 0644")

        assert first.decode("utf-8") == LINE + "\n"
        print("PASS output is the line plus one newline, as UTF-8")

        write_entry(scratch)
        second = target.read_bytes()
        assert hashlib.sha256(first).digest() == hashlib.sha256(second).digest()
        assert first == second
        print("PASS rerun is byte-identical")

        leftovers = [p.name for p in Path(scratch).iterdir() if p != target]
        assert not leftovers, f"temporary files left behind: {leftovers}"
        print("PASS no temporary files left behind")

    print("All self-tests passed.")


def main(argv):
    if argv == ["--print"]:
        print(check_line(LINE))
        return 0
    if argv == ["--self-test"]:
        run_self_test()
        return 0
    if argv:
        print("usage: python3 main.py [--print | --self-test]", file=sys.stderr)
        return 2
    write_entry(destination_dir())
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
