"""Language registry and detection."""

from nucedit.languages.base import Language, PlainText
from nucedit.languages.mcnp import MCNP
from nucedit.languages.openmc import OpenMCPython, OpenMCXML
from nucedit.languages.serpent import Serpent
from nucedit.languages.shell import Shell
from nucedit.languages.sources4c import Sources4C
from nucedit.languages.outputs import MCNPOutput, SerpentBumat, SerpentOutput, Sources4COutput
from nucedit.languages.scale import Scale
from nucedit.languages.scale_output import ScaleOutput

LANGUAGES: list[Language] = [Serpent(), MCNP(), OpenMCPython(), OpenMCXML(), Sources4C(), Scale(), Shell(),
                             SerpentOutput(), SerpentBumat(), Sources4COutput(), MCNPOutput(), ScaleOutput(), PlainText()]
BY_ID = {l.id: l for l in LANGUAGES}


def detect(path: str, text: str) -> Language:
    best, score = BY_ID["plain"], 0
    for lang in LANGUAGES:
        s = lang.detect(path or "", text or "")
        if s > score:
            best, score = lang, s
    return best


def reload_reference():
    """Re-read user JSON reference files."""
    for lang in LANGUAGES:
        if hasattr(lang, "__init__") and lang.id != "plain":
            try:
                lang.__init__()
            except TypeError:
                pass
