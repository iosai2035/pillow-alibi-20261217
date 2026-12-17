#!/usr/bin/env python3
"""The Pillow's Alibi: One Funny Line.

A deterministic tournament of original pillow-defence one-liners.

The brief asks for exactly one funny English line, at most 160 characters,
spoken by a pillow defending itself for making its owner late.  Rather than
printing the first joke that came to mind, this program fields a bench of
candidates built on different comic engines (legal defence, hostage
negotiation, professional pride, betrayal by alarm clock, dream customs...)
and scores every one of them with a transparent rubric that mirrors the
judging: unexpected punchline, distinct pillow voice, and immediate clarity,
plus computed bonuses for pillow-specific detail, economy, and a punchline
that lands at the very end of the line.

Everything is deterministic: no randomness, no clock, no network, standard
library only.  Run it a hundred times and the same pillow walks free.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass

MAX_CHARS = 160

# --------------------------------------------------------------------------
# The field: every candidate is an original line in first-person pillow
# voice.  `punch` records the phrase the joke turns on, so the scorer can
# reward lines whose punchline arrives last instead of trailing off into
# explanation.  The three craft scores (0-10) are the human judgement the
# rubric cannot compute from characters alone: how unexpected the turn is,
# how unmistakably a pillow is speaking, and how instantly it reads.
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Candidate:
    """One candidate alibi and its hand-assessed craft scores."""

    text: str
    engine: str
    punch: str
    surprise: int  # unexpected punchline, 0-10
    voice: int     # distinct pillow voice, 0-10
    clarity: int   # immediate clarity, 0-10


CANDIDATES: tuple[Candidate, ...] = (
    Candidate(
        "You hit snooze nine times, hugged me, and drooled on me — "
        "I wasn't holding you hostage; I was the feathered hostage.",
        "hostage negotiation",
        "feathered hostage",
        surprise=10, voice=9, clarity=10,
    ),
    Candidate(
        "Your Honor, I'm memory foam — I only held you in the exact "
        "shape you chose at every snooze.",
        "legal defence",
        "every snooze",
        surprise=9, voice=10, clarity=9,
    ),
    Candidate(
        "You flipped me to the cool side at seven and treated it like "
        "a lease renewal, then blamed the apartment.",
        "cool-side tenancy",
        "blamed the apartment",
        surprise=9, voice=9, clarity=8,
    ),
    Candidate(
        "You set five alarms and treated me like the sixth — the only "
        "one you could mute with your face.",
        "betrayal by alarm clock",
        "mute with your face",
        surprise=9, voice=8, clarity=10,
    ),
    Candidate(
        "Don't blame me for excelling: you hired a professional "
        "softener and expected a drill sergeant.",
        "professional pride",
        "drill sergeant",
        surprise=8, voice=8, clarity=9,
    ),
    Candidate(
        "I tried to wake you, but you punched me into shape, buried "
        "your face in me, and drooled on the evidence.",
        "tampered evidence",
        "drooled on the evidence",
        surprise=8, voice=9, clarity=9,
    ),
    Candidate(
        "My job is softening landings; if you wanted someone to launch "
        "you out of bed, you should have hired the floor.",
        "wrong employee",
        "hired the floor",
        surprise=8, voice=8, clarity=9,
    ),
    Candidate(
        "I whispered 'get up' in feathers; you translated it as "
        "'five more minutes' in drool.",
        "lost in translation",
        "in drool",
        surprise=7, voice=9, clarity=8,
    ),
    Candidate(
        "The alarm did its job at seven; you then negotiated a peace "
        "treaty with me until eight.",
        "peace treaty",
        "until eight",
        surprise=8, voice=7, clarity=9,
    ),
    Candidate(
        "I'm memory foam, so I remember every 'just five minutes' "
        "since 2019 — frankly, I'm tired too.",
        "memory-foam grievance",
        "I'm tired too",
        surprise=8, voice=10, clarity=8,
    ),
    Candidate(
        "I admit I'm a bag of feathers, but you're the one who "
        "trusted me with your career.",
        "misplaced trust",
        "with your career",
        surprise=7, voice=9, clarity=9,
    ),
    Candidate(
        "I kept the cool side ready like a professional; you kept "
        "flipping me like that counted as getting up.",
        "professional pride",
        "counted as getting up",
        surprise=8, voice=9, clarity=9,
    ),
    Candidate(
        "In my defense, your head weighs like a bowling ball and "
        "your dream had a sequel.",
        "dream customs",
        "had a sequel",
        surprise=7, voice=8, clarity=8,
    ),
    Candidate(
        "I'm not late-making, I'm late-absorbing — there's a "
        "difference, and most of it is drool.",
        "job description",
        "most of it is drool",
        surprise=7, voice=8, clarity=8,
    ),
    Candidate(
        "You hugged me, flipped me, and punched me into shape; at "
        "some point, this stopped being sleep and became a relationship.",
        "it got serious",
        "became a relationship",
        surprise=8, voice=8, clarity=8,
    ),
    Candidate(
        "Customs detained your dream at the border; I only stamped "
        "'five more minutes' because you looked peaceful.",
        "dream customs",
        "looked peaceful",
        surprise=8, voice=7, clarity=7,
    ),
    Candidate(
        "If I wanted you late, I'd hide the cool side — instead, I "
        "served it fresh at 6:58.",
        "alibi by timestamp",
        "fresh at 6:58",
        surprise=7, voice=9, clarity=9,
    ),
    Candidate(
        "I have no hands and no snooze button, just a head-shaped "
        "dent proving you were the one who stayed.",
        "physical evidence",
        "one who stayed",
        surprise=8, voice=10, clarity=9,
    ),
    Candidate(
        "I rest my case — preferably under your head, exactly where "
        "you kept putting it until 8:47.",
        "closing argument",
        "until 8:47",
        surprise=9, voice=9, clarity=9,
    ),
    Candidate(
        "Blame gravity: your head sank into me, I rose around it, "
        "and together we built the softest trap.",
        "physics did it",
        "softest trap",
        surprise=7, voice=8, clarity=8,
    ),
)

# Details only a pillow would know.  Specificity beats generic softness:
# a line that mentions drool, the cool side, or being flipped could not be
# spoken by a duvet, a mattress, or an alarm clock.
PILLOW_TERMS: tuple[str, ...] = (
    "feather", "drool", "snooze", "cool side", "memory foam", "flip",
    "hug", "punch", "alarm", "dream", "dent", "mattress", "soft",
    "head", "face", "shape", "bed",
)

# Words that signal a joke reaching for filler instead of a picture.
GENERIC_TERMS: tuple[str, ...] = ("stuff", "thing", "whatever", "somehow")

# Case-insensitive: a line may open with "My job is..." and still be the
# pillow speaking.  (The first --check run caught exactly that case.)
FIRST_PERSON = re.compile(r"\b(I|me|my|mine|myself)\b", re.IGNORECASE)


@dataclass(frozen=True)
class Score:
    """Full, auditable score breakdown for one candidate."""

    text: str
    engine: str
    chars: int
    surprise_pts: float
    voice_pts: float
    clarity_pts: float
    specificity_pts: float
    economy_pts: float
    tail_pts: float
    penalty_pts: float
    total: float
    pillow_terms: tuple[str, ...]
    penalties: tuple[str, ...]


def _economy_points(chars: int) -> float:
    """Reward the sweet spot: long enough for a setup, short enough to snap.

    Full marks at 80-125 characters, tapering outside that band.  A line
    near the 160 cap is usually explaining itself; a very short one rarely
    builds the confident expectation a punchline needs to pivot from.
    """
    if 80 <= chars <= 125:
        return 5.0
    if chars < 80:
        return max(0.0, 5.0 - (80 - chars) * 0.1)
    return max(0.0, 5.0 - (chars - 125) * 0.15)


def _tail_points(candidate: Candidate) -> float:
    """Reward a punchline that is the last thing the reader hears."""
    text = candidate.text.rstrip(".!?\"' ")
    if text.endswith(candidate.punch):
        return 5.0
    start = text.rfind(candidate.punch)
    if start < 0:
        return 0.0
    return round(5.0 * (start + len(candidate.punch)) / len(text), 2)


def score_candidate(candidate: Candidate) -> Score:
    """Score one candidate out of 100 under the published rubric.

    Judging criteria dominate (80 points): unexpected punchline x3.0,
    pillow voice x2.5, immediate clarity x2.5.  Computed craft adds up to
    20: specificity (2 per distinct pillow-only detail, capped at 10),
    economy (5), and punchline-tail position (5).  Penalties then apply
    for breaking the brief or blunting the joke.
    """
    text = candidate.text
    lowered = text.lower()
    terms = tuple(term for term in PILLOW_TERMS if term in lowered)

    penalties: list[str] = []
    penalty = 0.0
    if len(text) > MAX_CHARS:
        penalty += 50.0
        penalties.append(f"over {MAX_CHARS} characters (-50)")
    if not FIRST_PERSON.search(text):
        penalty += 15.0
        penalties.append("not first-person pillow voice (-15)")
    for word in GENERIC_TERMS:
        if re.search(rf"\b{word}\b", lowered):
            penalty += 2.0
            penalties.append(f"generic word '{word}' (-2)")
    tail = _tail_points(candidate)
    if tail < 5.0:
        penalty += 3.0
        penalties.append("explains after the punchline (-3)")

    surprise_pts = candidate.surprise * 3.0
    voice_pts = candidate.voice * 2.5
    clarity_pts = candidate.clarity * 2.5
    specificity_pts = min(10.0, 2.0 * len(terms))
    economy_pts = _economy_points(len(text))
    total = (
        surprise_pts + voice_pts + clarity_pts
        + specificity_pts + economy_pts + tail - penalty
    )
    return Score(
        text=text,
        engine=candidate.engine,
        chars=len(text),
        surprise_pts=surprise_pts,
        voice_pts=voice_pts,
        clarity_pts=clarity_pts,
        specificity_pts=specificity_pts,
        economy_pts=round(economy_pts, 2),
        tail_pts=tail,
        penalty_pts=penalty,
        total=round(total, 2),
        pillow_terms=terms,
        penalties=tuple(penalties),
    )


def rank(candidates: tuple[Candidate, ...] = CANDIDATES) -> list[Score]:
    """Rank all candidates deterministically.

    Ties break toward the more surprising line, then the stronger pillow
    voice, then alphabetically — never toward whichever happened to be
    typed first, and never randomly.
    """
    by_text = {c.text: c for c in candidates}
    scores = [score_candidate(c) for c in candidates]
    scores.sort(
        key=lambda s: (
            -s.total,
            -by_text[s.text].surprise,
            -by_text[s.text].voice,
            s.text,
        )
    )
    return scores


def why_it_won(winner: Score, runner_up: Score) -> list[str]:
    """Explain the verdict in terms of the rubric, not vibes."""
    return [
        f"Unexpected punchline: {winner.surprise_pts:.0f}/30 — the setup "
        "casts the pillow as captor; the last three words reverse it.",
        f"Pillow voice: {winner.voice_pts:.1f}/25 — "
        f"{', '.join(winner.pillow_terms)} are details only the pillow "
        "could testify about.",
        f"Immediate clarity: {winner.clarity_pts:.0f}/25 — one read, "
        "no decoding, and the defence is complete before the punch lands.",
        f"Craft: specificity {winner.specificity_pts:.0f}/10, economy "
        f"{winner.economy_pts:.0f}/5 at {winner.chars} characters, "
        f"punchline-tail {winner.tail_pts:.0f}/5 (nothing after the joke).",
        f"Margin: {winner.total:.2f} vs {runner_up.total:.2f} for the "
        f"runner-up ({runner_up.engine}).",
    ]


def print_report(scores: list[Score], top: int) -> None:
    """Print the winning line, why it won, and the scoreboard."""
    winner, runner_up = scores[0], scores[1]
    rule = "=" * 72
    print(rule)
    print("THE PILLOW'S ALIBI — ONE FUNNY LINE")
    print(rule)
    print()
    print(f'  "{winner.text}"')
    print()
    print(f"  {winner.chars} characters (limit {MAX_CHARS}) · "
          f"engine: {winner.engine} · score {winner.total:.2f}/100")
    print()
    print("WHY IT WON")
    for line in why_it_won(winner, runner_up):
        print(f"  - {line}")
    print()
    shown = scores if top <= 0 else scores[:top]
    print(f"SCOREBOARD (top {len(shown)} of {len(scores)})")
    print(f"  {'#':>2}  {'score':>6}  {'chars':>5}  engine / line")
    for i, s in enumerate(shown, start=1):
        print(f"  {i:>2}  {s.total:>6.2f}  {s.chars:>5}  {s.engine}")
        print(f"      {s.text}")


def run_checks() -> list[str]:
    """Self-verification: every claim the README makes, asserted."""
    results: list[str] = []
    scores = rank()
    assert len(CANDIDATES) >= 16, "field must hold at least 16 candidates"
    results.append(f"field size {len(CANDIDATES)} >= 16")
    assert len({c.text for c in CANDIDATES}) == len(CANDIDATES)
    results.append("all candidate lines are unique")
    over = [c.text for c in CANDIDATES if len(c.text) > MAX_CHARS]
    assert not over, f"candidates over {MAX_CHARS} chars: {over}"
    results.append(f"every candidate <= {MAX_CHARS} characters "
                   f"(longest {max(len(c.text) for c in CANDIDATES)})")
    for c in CANDIDATES:
        assert FIRST_PERSON.search(c.text), f"not first person: {c.text}"
        assert c.punch in c.text, f"punch phrase missing: {c.text}"
        assert 0 <= c.surprise <= 10 and 0 <= c.voice <= 10
        assert 0 <= c.clarity <= 10
    results.append("every candidate is first-person with its punch "
                   "phrase present and craft scores within 0-10")
    totals = [s.total for s in scores]
    assert totals == sorted(totals, reverse=True)
    results.append("scoreboard is sorted best-first")
    again = rank()
    assert [s.text for s in again] == [s.text for s in scores]
    assert again[0].total == scores[0].total
    results.append("ranking is deterministic across recomputation")
    assert scores[0].chars <= MAX_CHARS
    results.append(f"winner is {scores[0].chars} characters "
                   f"(limit {MAX_CHARS})")
    assert scores[0].penalty_pts == 0.0, "winner must carry no penalties"
    assert scores[0].tail_pts == 5.0, "winner's punchline must land last"
    results.append("winner carries no penalties and its punchline "
                   "is the last thing heard")
    assert scores[0].total > scores[1].total, "winner must win outright"
    results.append(f"winner wins outright by "
                   f"{scores[0].total - scores[1].total:.2f} points "
                   f"({scores[0].total:.2f} vs {scores[1].total:.2f})")
    engines = {c.engine for c in CANDIDATES}
    assert len(engines) >= 10, "field must span many comic engines"
    results.append(f"field spans {len(engines)} distinct comic engines")
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="The Pillow's Alibi: one funny line, chosen by rubric."
    )
    parser.add_argument("--all", action="store_true",
                        help="show the full scoreboard, not just the top")
    parser.add_argument("--top", type=int, default=5, metavar="N",
                        help="show the top N lines (default 5)")
    parser.add_argument("--check", action="store_true",
                        help="run self-verification and exit")
    parser.add_argument("--json", action="store_true",
                        help="emit the full ranking as JSON")
    args = parser.parse_args(argv)

    if args.check:
        for line in run_checks():
            print(f"PASS  {line}")
        winner = rank()[0]
        print(f'PASS  winner: "{winner.text}"')
        return 0

    scores = rank()
    if args.json:
        payload = {
            "winner": scores[0].text,
            "winner_chars": scores[0].chars,
            "winner_score": scores[0].total,
            "limit": MAX_CHARS,
            "candidates": len(scores),
            "ranking": [asdict(s) for s in scores],
        }
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return 0

    print_report(scores, top=0 if args.all else max(1, args.top))
    return 0


if __name__ == "__main__":
    sys.exit(main())
