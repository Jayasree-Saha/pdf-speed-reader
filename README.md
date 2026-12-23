# PDF Speed Reader

A local desktop application for reading the original PDF with a moving
highlight. It never uploads or modifies your PDF.

## Ubuntu installation

Python 3.9 or newer is recommended. Open a terminal in the extracted
`PDF_Speed_Reader` folder.

```bash
sudo apt update
sudo apt install python3-tk python3-venv
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py
```

If you already have a Python environment with Tkinter, just install the
requirements and run `python main.py`. For Conda, use a fresh environment if
the existing environment is old.

To open a specific PDF directly:
```bash
python main.py "/path/to/paper.pdf"
```

## How to use

1. Select **Open PDF…** and choose a file.
2. Set **WPM** (words per minute, 60–1500) and **Words/group** (1–10).
   Press Enter after typing a value, or use the spinbox arrows.
3. Click **Play**. The highlighted group moves automatically, scrolling and
   turning pages when needed. A short last group gets a proportionally shorter
   interval.
4. Click **Pause** to stop, or click any word on the page to reposition.
5. Use **Reading order → Two columns** to try left-column-first reading on
   conference papers. Choose **PDF order** or **Top to bottom** if necessary.
6. Choose a highlight color, zoom, or use Fit width. The page navigation controls
   and progress bar show your location.

The bottom status line shows the current word range and timing.
The progress bar tracks the highlighted position on the current page.

## Timing

`milliseconds = 60000 × highlighted words / WPM`

At 300 WPM, 3 words remain highlighted for 600 ms. At 600 WPM, the same group
remains highlighted for 300 ms. Groups advance without overlap. Changing the
settings during playback restarts the current group's timer; resuming a paused
group displays it for its full interval again. Actual timing can be slightly
slower on heavy pages during rendering.

## Shortcuts

- Ctrl+O: Open a PDF
- Space: Play/pause (when the reader canvas has focus)
- Left/Right arrows: Previous/next group (when the canvas has focus)
- Mouse wheel: Scroll the page
- Click a word: Read from it

## Files

- `main.py`: Tkinter viewer, controls, timer, PDF rendering.
- `reader_core.py`: Word extraction, page coordinates, grouping and interval.
- `requirements.txt`: Python dependency.
- `tests/test_reader_core.py`: Tests for timing, text extraction, rotation,
  click hit-testing and two-column reading.

Run tests from the project folder:
```bash
python -m unittest discover -s tests -v
```

## Limitations

- Text-based PDFs are supported. Scanned pages need OCR first; playback skips
  pages without selectable text. Password-protected files prompt for a password.
- Reading order depends on the PDF's embedded text blocks. Two-column order is
  a heuristic, not a full document layout analysis system; equations, complex
  tables and captions can still appear in an unexpected order.
- The reader does not yet save a reading history or skip references/equations.
- This is a first version; it is designed for desktop use.
