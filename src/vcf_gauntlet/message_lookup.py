"""Compare a tool message with the kinds of lines retained in the corpus record."""

import re
from collections import defaultdict
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from typing import TypedDict

from .catalogue import Defect
from .messages import message_id, retained_lines
from .repair_pages import SITE
from .results import Results

MESSAGE_INDEX_URL = SITE + "messages.html"
_MARK = "<v>"
# The path alternatives form one expression. Each later rule runs on its result.
_VARIABLES = (
    re.compile(
        r"\{workdir\}[^\s'\"\x60]*|"
        r"(?<![A-Za-z0-9_.])(?:~|\.{1,2}|[A-Za-z]:)?(?:[/\\][A-Za-z0-9_.~+{}-]+)+|"
        r"(?<![A-Za-z0-9_.])[A-Za-z0-9_.~+{}-]+(?:[/\\][A-Za-z0-9_.~+{}-]+)+\.[A-Za-z][A-Za-z0-9]{0,4}(?![A-Za-z0-9_])|"
        r"(?<![A-Za-z0-9_.])[A-Za-z0-9_.~+-]+\.(?:vcf|bcf|gz|bgz|tbi|csi|idx|fa|fasta|fna|fai|dict|pvar|psam|pgen|bed|bim|fam|bam|cram|zst|txt|tsv|csv)(?![A-Za-z0-9_])"
    ),
    re.compile(r"(?<![A-Za-z0-9])(['\"\x60])[^'\"\x60\s()]{1,60}\1(?![A-Za-z0-9])"),
    re.compile(r"(?<![A-Za-z0-9])[ACGTN]+>[ACGTN]+(?![A-Za-z0-9])"),
    re.compile(
        r"(?<![A-Za-z0-9])[0-9]{1,2}-(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)(?![A-Za-z0-9])"
    ),
    re.compile(r"(?<![A-Za-z0-9_.])[A-Za-z0-9_.]+:[0-9]+(?![A-Za-z0-9_])"),
    re.compile(r"(?<![A-Za-z0-9_])[Cc]hr[0-9A-Z][0-9A-Za-z_]*(?![A-Za-z0-9_])"),
    re.compile(r"(?<![A-Za-z0-9_'])[ACGTN](?![A-Za-z0-9_'])"),
    re.compile(r"(?<![A-Za-z0-9_])[0-9]+(?![A-Za-z0-9_])"),
)
_NAME_SUFFIX = re.compile(r"(?<=[A-Za-z_])[0-9]+(?![A-Za-z0-9_])")
_TOKEN = re.compile(r"<v>|[a-z0-9_]+")
Form = tuple[str, ...]


def collapse_line(line: str) -> str:
    """Keep the first 2,000 characters after collapsing white space."""
    return " ".join(line.split())[:2000]


def line_form(collapsed: str) -> Form:
    """Turn a collapsed line into tokens, retaining the places of variable fields."""
    for pattern in _VARIABLES:
        collapsed = pattern.sub(" <v> ", collapsed)
    text = _NAME_SUFFIX.sub("", collapsed).lower()
    form: list[str] = []
    for token in _TOKEN.findall(text):
        if token == _MARK and form and form[-1] == _MARK:
            continue
        form.append(token)
    return tuple(form)


class PrintedBy(TypedDict):
    tool: str
    version: str
    operations: list[str]


class TestFile(TypedDict):
    id: str
    title: str
    url: str


class RecordedMatch(TypedDict):
    score: float
    recorded_line: str
    recorded_lines: int
    tools: list[PrintedBy]
    clean_file: bool
    defects: list[TestFile]
    url: str


@dataclass
class _Sources:
    pairs: set[tuple[str, str]] = field(default_factory=set)
    runs: set[tuple[str, str]] = field(default_factory=set)


@dataclass
class _Kind:
    first_pair: tuple[str, str]
    words: Form
    # Spaces on both ends keep a substring search on whole words.
    phrase: str
    details: RecordedMatch


def _recorded_kind(
    form: Form, sources: _Sources, record: Results, titles: dict[str, str]
) -> _Kind:
    operations: dict[str, set[str]] = defaultdict(set)
    defects = set()
    clean = False
    for file, operation in sources.runs:
        operations[record.operation_tools[operation]].add(operation)
        defect = record.files[file]
        if defect is None:
            clean = True
        else:
            defects.add(defect)
    tool, line = min(sources.pairs)
    details = RecordedMatch(
        score=1.0,
        recorded_line=line,
        recorded_lines=len(sources.pairs),
        tools=[
            PrintedBy(tool=name, version=record.versions[name], operations=sorted(ops))
            for name, ops in sorted(operations.items())
        ],
        clean_file=clean,
        defects=[]
        if clean
        else [
            TestFile(id=id_, title=titles[id_], url=f"{SITE}defects/{id_}.html")
            for id_ in sorted(defects)
        ],
        url=f"{MESSAGE_INDEX_URL}#{message_id(tool, line)}",
    )
    words = tuple(token for token in form if token != _MARK)
    return _Kind((tool, line), words, " " + " ".join(words) + " ", details)


class MessageIndex:
    """Index exact forms and the evidence for each kind once for a whole input."""

    def __init__(self, record: Results, catalogue: tuple[Defect, ...]) -> None:
        sources: dict[Form, _Sources] = defaultdict(_Sources)
        for run, row in record.rows.items():
            for line in retained_lines(row):
                if line.startswith((" ", "\t")):
                    continue
                form = line_form(collapse_line(line))
                if form and form != (_MARK,):
                    sources[form].pairs.add((row["tool"], line))
                    sources[form].runs.add(run)
        titles = {entry.id: entry.title for entry in catalogue}
        self.kinds = {
            form: _recorded_kind(form, group, record, titles)
            for form, group in sources.items()
        }

    def match(self, form: Form) -> tuple[str, list[RecordedMatch]]:
        if form in self.kinds:
            return "same", [self.kinds[form].details]

        words = tuple(token for token in form if token != _MARK)
        phrase = " " + " ".join(words) + " "
        parts = [
            kind
            for kind in self.kinds.values()
            if min(len(words), len(kind.words)) >= 4
            and (phrase in kind.phrase or kind.phrase in phrase)
        ]
        scored = []
        for kind in parts or self.kinds.values():
            matcher = SequenceMatcher(None, words, kind.words, autojunk=False)
            if not parts and (
                matcher.real_quick_ratio() < 0.7 or matcher.quick_ratio() < 0.7
            ):
                continue
            score = matcher.ratio()
            if parts or score >= 0.7:
                scored.append((score, kind))
        scored.sort(key=lambda pair: (-pair[0], pair[1].first_pair))
        matches: list[RecordedMatch] = []
        for score, kind in scored[:3]:
            match = kind.details.copy()
            match["score"] = round(score, 2)
            matches.append(match)
        if not matches:
            return "none", []
        return ("part" if parts else "similar"), matches
