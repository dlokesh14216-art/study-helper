import os

NOTES_FOLDER = os.path.join(os.path.expanduser("~"), "study_notes")
os.makedirs(NOTES_FOLDER, exist_ok=True)


def _read_text(path):
    if path.lower().endswith(".pdf"):
        from pypdf import PdfReader
        reader = PdfReader(path)
        return "\n".join((page.extract_text() or "") for page in reader.pages)
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        return f.read()


def list_my_files() -> str:
    """Lists the files in the student's notes folder. Use this first when the student asks about 'my notes', 'my file', 'my book' or 'my chapter'."""
    files = os.listdir(NOTES_FOLDER)
    if not files:
        return "The notes folder is empty."
    return "Files: " + ", ".join(files)


def read_my_file(filename: str) -> str:
    """Reads one file (.txt, .md or .pdf) from the student's notes folder and returns its text. Use it to answer from the student's own material, to summarize it, or to make quizzes from it."""
    path = os.path.join(NOTES_FOLDER, os.path.basename(filename))
    if not os.path.exists(path):
        return f"File not found: {filename}. Use list_my_files to see the names."
    try:
        return _read_text(path)[:30000]
    except Exception as e:
        return f"Could not read the file: {e}"


def search_my_notes(keyword: str) -> str:
    """Searches all files in the student's notes folder for a word and returns the matching parts. Use one or two important words, like 'photosynthesis'. Use when the answer might be in the student's notes."""
    results = []
    key = keyword.lower()
    for name in os.listdir(NOTES_FOLDER):
        try:
            text = _read_text(os.path.join(NOTES_FOLDER, name))
        except Exception:
            continue
        low = text.lower()
        start = 0
        count = 0
        while count < 3:
            i = low.find(key, start)
            if i == -1:
                break
            piece = text[max(0, i - 200): i + 400].replace("\n", " ")
            results.append(f"[{name}] ..." + piece + "...")
            start = i + 400
            count += 1
    return "\n\n".join(results) if results else "No matches found in the notes."