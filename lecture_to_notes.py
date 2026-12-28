#!/usr/bin/env python3
"""Lecture-to-Notes: turn a class recording, transcript, picture, screenshot,
PDF or text notes into structured notes.

Free-tier friendly, zero dependencies (Python 3.10+ standard library only).

  * With GROQ_API_KEY   -> Groq Whisper transcription + Groq structuring.
  * With GEMINI_API_KEY -> Gemini transcription + Gemini structuring.
  * With no key at all  -> offline deterministic structurer for transcripts,
                           so the demo works anywhere.

Keys are read from the environment only. Never hard-code a key.
Part of the Companion by MIDE family: https://github.com/1xbuxx/companion
"""
from __future__ import annotations

import argparse
import base64
import json
import mimetypes
import os
import re
import sys
import urllib.request
import uuid
from pathlib import Path

GROQ_BASE = "https://api.groq.com/openai/v1"
GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta"
WHISPER_MODEL = os.environ.get("WHISPER_MODEL", "whisper-large-v3-turbo")
GROQ_CHAT_MODEL = os.environ.get("GROQ_CHAT_MODEL", "openai/gpt-oss-120b")
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")

# Vocabulary that helps a transcriber spell faint academic words. It is a
# spelling hint only: the model is told never to insert words from this list.
DEFAULT_GLOSSARY = (
    "sovereignty, hegemony, hegemonic state, realism, liberalism, "
    "constructivism, balance of power, deterrence, diplomacy, foreign policy, "
    "international organisations, political economy, geopolitics, anarchy, "
    "national interest, territorial integrity, statehood"
)

STRUCTURE_PROMPT = """You turn a lecture transcript into clean study notes.

Rules:
- Keep the lecturer's meaning. Invent nothing: no new facts, scholars,
  quotations, dates or examples that were not said.
- Remove repetition, filler, side chatter and background talk. Keep a
  genuinely good student question, labelled "Student question:".
- Structure as: a topic title, then subtopics in teaching order. Under each
  subtopic use, where the material supports it: Definition, Explanation,
  Key points (bullets), Example, Lecturer noted (only points the lecturer
  explicitly emphasised), Conclusion.
- Lists the lecturer gave (types, functions, elements, causes, effects)
  become real bullet or numbered points, preserving A/B/C and 1A/1B markers.
- If two distinct topics were taught, structure Topic 1 and Topic 2
  separately; never merge them.
- Short paragraphs, plain English first, academic terms defined.
- Output Markdown only. No preamble about what you did.
{context}
Transcript:
---
{transcript}
---"""


# --------------------------------------------------------------------------
# Offline deterministic structurer (no API key needed)
# --------------------------------------------------------------------------

_FILLER = re.compile(
    r"^(um+|uh+|erm+|you know|okay so|so basically|right\?|bring out a video)[,.]?\s+",
    re.IGNORECASE,
)
_HEADING_HINT = re.compile(
    r"^(topic|subtopic|chapter|unit|part)\s*\d*\s*[:.\-]\s*(.+)$", re.IGNORECASE
)
_LIST_LEAD = re.compile(
    r"\b(types|functions|elements|characteristics|causes|effects|features|"
    r"principles|pillars|components|stages|steps)\s+of\b[^:]*:\s*(.+)$",
    re.IGNORECASE,
)


def _sentences(text: str) -> list[str]:
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return []
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"'])", text)
    return [p.strip() for p in parts if p.strip()]


def _dedupe(sentences: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for s in sentences:
        key = re.sub(r"[^a-z0-9 ]", "", s.lower()).strip()
        key = re.sub(r"\s+", " ", key)
        if key and key not in seen:
            seen.add(key)
            out.append(s)
    return out


def structure_offline(transcript: str, title: str = "Lecture Notes") -> str:
    """Structure a transcript without any AI provider.

    Conservative by design: it only rearranges what was said — headings that
    are already marked, list lead-ins, deduplication, short paragraphs.
    """
    lines = [ln.strip() for ln in transcript.splitlines() if ln.strip()]
    has_topic = any(
        (m := _HEADING_HINT.match(ln)) and m.group(1).lower() != "subtopic"
        for ln in lines)
    blocks: list[str] = [] if has_topic else [f"# {title}"]
    body: list[str] = []

    def flush_body() -> None:
        if not body:
            return
        for sent in _dedupe(_sentences(" ".join(body))):
            blocks.append(_FILLER.sub("", sent))
        body.clear()

    for line in lines:
        heading = _HEADING_HINT.match(line)
        if heading:
            flush_body()
            kind = heading.group(1).lower()
            name = heading.group(2).strip().rstrip(".")
            blocks.append(f"{'##' if kind == 'subtopic' else '#'} {name}")
            continue
        listing = _LIST_LEAD.search(line)
        if listing and "," in listing.group(2):
            flush_body()
            lead = line[: listing.start(2)].rstrip(" :")
            rest = listing.group(2)
            first_sentence, _, remainder = rest.partition(". ")
            items = [i.strip(" .") for i in
                     re.split(r",| and ", first_sentence) if i.strip(" .")]
            if remainder:
                body.append(remainder)
            blocks.append(f"**{lead}:**")
            blocks.extend(f"- {i[0].upper() + i[1:]}" for i in items if i)
            continue
        body.append(line)
    flush_body()
    return "\n\n".join(blocks) + "\n"


# --------------------------------------------------------------------------
# Providers (optional, free-tier friendly)
# --------------------------------------------------------------------------

def _post_json(url: str, payload: dict, headers: dict, timeout: int = 120) -> dict:
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", **headers},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode())


def transcribe_groq(audio: Path, glossary: str) -> str:
    boundary = uuid.uuid4().hex
    mime = mimetypes.guess_type(audio.name)[0] or "application/octet-stream"
    prompt = (
        "English lecture. Spell academic terms correctly, e.g. "
        f"{glossary}. Never insert a word that was not said."
    )[:800]
    parts = []
    for name, value in (("model", WHISPER_MODEL), ("language", "en"),
                        ("prompt", prompt), ("response_format", "json")):
        parts.append(
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"{name}\""
            f"\r\n\r\n{value}\r\n".encode()
        )
    parts.append(
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; "
        f"filename=\"{audio.name}\"\r\nContent-Type: {mime}\r\n\r\n".encode()
        + audio.read_bytes() + b"\r\n"
    )
    parts.append(f"--{boundary}--\r\n".encode())
    req = urllib.request.Request(
        f"{GROQ_BASE}/audio/transcriptions",
        data=b"".join(parts),
        headers={
            "Authorization": f"Bearer {os.environ['GROQ_API_KEY']}",
            "Content-Type": f"multipart/form-data; boundary={boundary}",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=300) as resp:
        return json.loads(resp.read().decode()).get("text", "").strip()


def transcribe_gemini(audio: Path, glossary: str) -> str:
    mime = mimetypes.guess_type(audio.name)[0] or "audio/mpeg"
    payload = {"contents": [{"parts": [
        {"text": "Transcribe this English lecture exactly as spoken. Spell "
                 f"academic terms correctly, e.g. {glossary}. Never insert "
                 "a word, place or country that was not said. Output the "
                 "transcript only."},
        {"inline_data": {"mime_type": mime,
                         "data": base64.b64encode(audio.read_bytes()).decode()}},
    ]}]}
    data = _post_json(
        f"{GEMINI_BASE}/models/{GEMINI_MODEL}:generateContent", payload,
        {"x-goog-api-key": os.environ["GEMINI_API_KEY"]}, timeout=300)
    return _gemini_text(data)


def _gemini_text(data: dict) -> str:
    try:
        return "".join(
            p.get("text", "")
            for p in data["candidates"][0]["content"]["parts"]
        ).strip()
    except (KeyError, IndexError, TypeError):
        return ""


def structure_ai(transcript: str, context: str) -> str | None:
    prompt = STRUCTURE_PROMPT.format(context=context, transcript=transcript)
    if os.environ.get("GEMINI_API_KEY"):
        data = _post_json(
            f"{GEMINI_BASE}/models/{GEMINI_MODEL}:generateContent",
            {"contents": [{"parts": [{"text": prompt}]}]},
            {"x-goog-api-key": os.environ["GEMINI_API_KEY"]})
        return _gemini_text(data) or None
    if os.environ.get("GROQ_API_KEY"):
        data = _post_json(
            f"{GROQ_BASE}/chat/completions",
            {"model": GROQ_CHAT_MODEL,
             "messages": [{"role": "user", "content": prompt}]},
            {"Authorization": f"Bearer {os.environ['GROQ_API_KEY']}"})
        try:
            return data["choices"][0]["message"]["content"].strip() or None
        except (KeyError, IndexError, TypeError):
            return None
    return None


# --------------------------------------------------------------------------
# Capture: picture / screenshot / PDF / text notes
# --------------------------------------------------------------------------

CAPTURE_PROMPT = (
    "Transcribe every word visible in this image of study notes, in reading "
    "order: headings, lines, dates, numbers, list items and margin notes. "
    "Correct only a clearly missing or poorly written word, marked "
    "[filled: ...]. Mark genuinely unreadable text [unclear]. Preserve the "
    "language as written. Do not summarise, revise or add anything. "
    "Output the transcription only."
)


def capture_image_gemini(image: Path) -> str:
    mime = mimetypes.guess_type(image.name)[0] or "image/jpeg"
    payload = {"contents": [{"parts": [
        {"text": CAPTURE_PROMPT},
        {"inline_data": {"mime_type": mime,
                         "data": base64.b64encode(image.read_bytes()).decode()}},
    ]}]}
    data = _post_json(
        f"{GEMINI_BASE}/models/{GEMINI_MODEL}:generateContent", payload,
        {"x-goog-api-key": os.environ["GEMINI_API_KEY"]}, timeout=300)
    return _gemini_text(data)


def capture_image_groq(image: Path) -> str:
    mime = mimetypes.guess_type(image.name)[0] or "image/jpeg"
    data_url = (f"data:{mime};base64,"
                + base64.b64encode(image.read_bytes()).decode())
    model = os.environ.get("GROQ_VISION_MODEL",
                           "meta-llama/llama-4-scout-17b-16e-instruct")
    data = _post_json(
        f"{GROQ_BASE}/chat/completions",
        {"model": model, "messages": [{"role": "user", "content": [
            {"type": "text", "text": CAPTURE_PROMPT},
            {"type": "image_url", "image_url": {"url": data_url}},
        ]}]},
        {"Authorization": f"Bearer {os.environ['GROQ_API_KEY']}"}, timeout=300)
    try:
        return data["choices"][0]["message"]["content"].strip()
    except (KeyError, IndexError, TypeError):
        return ""


def extract_pdf_text(raw: bytes) -> str:
    """Best-effort PDF text with no dependencies.

    Uses pypdf when the user happens to have it installed; otherwise reads
    literal text-showing operators from (possibly FlateDecode) streams.
    Scanned/image-only PDFs need the picture route instead.
    """
    try:
        import io
        from pypdf import PdfReader  # optional, not required
        reader = PdfReader(io.BytesIO(raw))
        return "\n".join((p.extract_text() or "") for p in reader.pages).strip()
    except Exception:
        pass
    import zlib
    chunks: list[str] = []
    for match in re.finditer(rb"stream\r?\n(.*?)endstream", raw, re.S):
        stream = match.group(1)
        try:
            stream = zlib.decompress(stream)
        except Exception:
            pass
        for lit in re.finditer(rb"\((?:\\.|[^\\()])*\)\s*Tj", stream):
            text = lit.group(0)[1:lit.group(0).rindex(b")")]
            text = text.replace(rb"\(", b"(").replace(rb"\)", b")") \
                       .replace(rb"\\", b"\\")
            chunks.append(text.decode("latin-1", "replace"))
        for arr in re.finditer(rb"\[(.*?)\]\s*TJ", stream, re.S):
            parts = re.findall(rb"\((?:\\.|[^\\()])*\)", arr.group(1))
            chunks.append("".join(
                p[1:-1].decode("latin-1", "replace") for p in parts))
    return "\n".join(c for c in chunks if c.strip()).strip()


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="lecture-to-notes",
        description="Record a class, get structured notes: topic, subtopics, "
                    "definition, explanation, key points.")
    ap.add_argument("input", nargs="?",
                    help="audio (mp3/m4a/wav), picture/screenshot "
                         "(jpg/png/webp), PDF, or text notes (.txt/.md); "
                         "omit to read text from stdin")
    ap.add_argument("-o", "--output", help="write Markdown notes here "
                                           "(default: print to stdout)")
    ap.add_argument("--course", default="",
                    help='course context, e.g. "IRS 205 Political Thought" '
                         "(vocabulary hint only, never inserted into notes)")
    ap.add_argument("--title", default="Lecture Notes")
    ap.add_argument("--offline", action="store_true",
                    help="never call an AI provider; deterministic structurer")
    ap.add_argument("--transcript-only", action="store_true",
                    help="print the transcript without structuring")
    args = ap.parse_args(argv)

    glossary = DEFAULT_GLOSSARY + (f", {args.course}" if args.course else "")
    audio_exts = {".mp3", ".m4a", ".wav", ".ogg", ".webm", ".mp4", ".flac"}
    image_exts = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".heic"}
    suffix = Path(args.input).suffix.lower() if args.input else ""

    if suffix in image_exts:
        image = Path(args.input)
        if args.offline:
            ap.error("pictures/screenshots need GEMINI_API_KEY or "
                     "GROQ_API_KEY for reading (text/PDF work offline)")
        if os.environ.get("GEMINI_API_KEY"):
            transcript = capture_image_gemini(image)
        elif os.environ.get("GROQ_API_KEY"):
            transcript = capture_image_groq(image)
        else:
            ap.error("set GEMINI_API_KEY or GROQ_API_KEY (free tiers work) "
                     "to read a picture/screenshot")
    elif suffix == ".pdf":
        transcript = extract_pdf_text(Path(args.input).read_bytes())
        if not transcript:
            ap.error("no text found in that PDF (it may be scanned images); "
                     "screenshot a page and pass the picture instead")
    elif suffix in audio_exts:
        audio = Path(args.input)
        if args.offline:
            ap.error("audio needs GROQ_API_KEY or GEMINI_API_KEY "
                     "(transcripts work fully offline)")
        if os.environ.get("GROQ_API_KEY"):
            transcript = transcribe_groq(audio, glossary)
        elif os.environ.get("GEMINI_API_KEY"):
            transcript = transcribe_gemini(audio, glossary)
        else:
            ap.error("set GROQ_API_KEY or GEMINI_API_KEY (free tiers work), "
                     "or pass a transcript file instead")
    elif args.input:
        transcript = Path(args.input).read_text(encoding="utf-8")
    else:
        transcript = sys.stdin.read()

    if not transcript.strip():
        print("Nothing to structure: empty transcript.", file=sys.stderr)
        return 1
    if args.transcript_only:
        result = transcript.strip() + "\n"
    else:
        context = (f"\nCourse context (vocabulary only): {args.course}\n"
                   if args.course else "")
        result = None
        if not args.offline:
            try:
                result = structure_ai(transcript, context)
            except Exception as exc:  # provider down/quota: never lose notes
                print(f"AI structuring unavailable ({exc}); "
                      "using the offline structurer.", file=sys.stderr)
        if not result:
            result = structure_offline(transcript, args.title)

    if args.output:
        Path(args.output).write_text(result, encoding="utf-8")
        print(f"Wrote {args.output}", file=sys.stderr)
    else:
        print(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
