# Lecture-to-Notes 🎓

**Record a class. Get structured notes.** Topic, subtopics, definition,
explanation, key points — instead of a wall of transcript.

Built by a broke college student (International Relations, Nigeria) who
listens in class instead of writing, then needs clean notes at exam time.
Extracted from [Companion by MIDE](https://github.com/1xbuxx/companion),
the study partner this little tool feeds into.

Zero dependencies. Python 3.10+ standard library only. Free-tier friendly:
works with a free Groq or Gemini key, and transcripts/PDFs/text restructure
fully offline with no key at all.

![Before and after: a raw lecture transcript becomes structured notes with topic, subtopics, bullet points and a lecturer-noted callout](assets/before-after.svg)

## What it takes in

![Workflow: lecture recording, picture or screenshot, PDF handout, or text transcript goes into Lecture-to-Notes and comes out as structured Markdown](assets/workflow.svg)

| Input | Example | Needs a key? |
|---|---|---|
| 🎙️ Lecture recording | `lecture.m4a`, `.mp3`, `.wav` | Groq or Gemini (free tier) |
| 📸 Picture / screenshot of notes | `notes.jpg`, `screenshot.png` | Gemini or Groq vision (free tier) |
| 📄 PDF notes | `handout.pdf` | No (text PDFs, offline) |
| 📝 Text / transcript | `transcript.txt`, or stdin | No |

## What comes out

Markdown study notes, structured the way a lecturer taught it:

```markdown
# Realism in International Relations

## The state and anarchy

**Definition:** …

**Explanation:** …

**Key points:**
- …
- …

**Lecturer noted:** anarchy is the starting point of realist reasoning…
```

Rules it follows: the lecturer's meaning is kept, nothing is invented (no
fake scholars, quotations or dates), repetition and side chatter are
removed, a good student question is kept and labelled, lists (types,
functions, elements…) become real bullet points, and two topics taught in
one recording are structured separately, never merged.

## Quick start (60 seconds, no key)

```bash
git clone https://github.com/1xbuxx/lecture-to-notes
cd lecture-to-notes
python3 lecture_to_notes.py examples/sample_transcript.txt
```

That runs the offline structurer on the sample. Save notes to a file:

```bash
python3 lecture_to_notes.py my_transcript.txt -o notes.md
cat transcript.txt | python3 lecture_to_notes.py --course "IRS 205" -o notes.md
python3 lecture_to_notes.py handout.pdf -o notes.md
```

## With a free AI key (recordings + pictures + smarter structuring)

Get a free key from [Groq](https://console.groq.com) or
[Google AI Studio](https://aistudio.google.com), then:

```bash
export GROQ_API_KEY="your-key"      # or: export GEMINI_API_KEY="your-key"

python3 lecture_to_notes.py lecture.m4a --course "IRS 207 New State in World Politics" -o notes.md
python3 lecture_to_notes.py screenshot.png -o notes.md
python3 lecture_to_notes.py notes.jpg --transcript-only
```

Keys are read from the environment only — never hard-code one, never commit
one. See `.env.example`.

| Variable | Default | Purpose |
|---|---|---|
| `GROQ_API_KEY` | — | Groq Whisper transcription + structuring |
| `GEMINI_API_KEY` | — | Gemini transcription, picture reading, structuring |
| `WHISPER_MODEL` | `whisper-large-v3-turbo` | Groq speech model |
| `GROQ_CHAT_MODEL` | `openai/gpt-oss-120b` | Groq structuring model |
| `GEMINI_MODEL` | `gemini-2.5-flash` | Gemini model |
| `GROQ_VISION_MODEL` | `meta-llama/llama-4-scout-17b-16e-instruct` | Groq picture model |

If a provider is down or out of quota, the tool falls back to the offline
structurer instead of losing your notes.

## Install as a command (optional)

```bash
pip install .
lecture-to-notes lecture.m4a -o notes.md
```

## Tests

```bash
python3 -m unittest discover -s tests -v
```

## Roadmap

- [ ] Long-lecture chunking (3-hour recordings, part by part)
- [ ] Lecturer-voice focus: dominant speaker only, chatter removed
- [ ] DOCX / PowerPoint / Pages note capture
- [ ] Hosted version for students who don't want setup → feeds
      [Companion](https://github.com/1xbuxx/companion)

## Topics

`lecture-notes` · `transcription` · `whisper` · `study-tools` · `education`
· `ai-notes` · `students` · `groq` · `gemini` · `python`

## Licence

MIT — see [LICENSE](LICENSE). Use it, fork it, star it if it saved your
exam week. ⭐
