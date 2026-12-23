"""Print the text of the PDF given on standard input. Runs in its own process; see resume.py."""
import io
import sys

from pypdf import PdfReader

from .resume import MAX_CHARACTERS, MAX_PAGES

MEMORY = 400 * 1024 * 1024


def main():
    if sys.platform != "win32":
        import resource

        resource.setrlimit(resource.RLIMIT_AS, (MEMORY, MEMORY))
    reader = PdfReader(io.BytesIO(sys.stdin.buffer.read()))
    if len(reader.pages) > MAX_PAGES:
        sys.exit(3)
    text = "\n".join(page.extract_text() or "" for page in reader.pages)
    sys.stdout.buffer.write(text[:MAX_CHARACTERS].encode("utf-8", "replace"))


main()
