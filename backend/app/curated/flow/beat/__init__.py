"""The steep's beat family: the negotiation that gives a story its pictures.
The material offers; the layout asks; one negotiation chooses by measured fit.
A new form is one row in `styles/magazine/beat.json` and one geometry in
`forms.GEOMETRY`; the core (`negotiate`) never changes for a new form.
"""

from .forms import BeatForm, BeatGeometry, Frame, geometry_for
from .gates import GateContext, gates, scene_gate, scene_quality
from .negotiate import BeatDecision, negotiate_beat
from .pool import BeatPool, BeatStill, content_identity

__all__ = [
    "BeatDecision",
    "BeatForm",
    "BeatGeometry",
    "BeatPool",
    "BeatStill",
    "Frame",
    "GateContext",
    "content_identity",
    "gates",
    "geometry_for",
    "negotiate_beat",
    "scene_gate",
    "scene_quality",
]
