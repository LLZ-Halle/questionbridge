"""QuestionBridge 0.24: Kompatibilitaetsweiche.

Stellt alle Namen von questionbridge_v022 aus dem Paket questionbridge bereit,
damit Tests und Aufrufe unveraendert funktionieren.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from questionbridge.model import *  # noqa: F401,F403
from questionbridge.common import *  # noqa: F401,F403
from questionbridge.media import *  # noqa: F401,F403
from questionbridge.ilias.feedback import *  # noqa: F401,F403
from questionbridge.ilias.numerical import *  # noqa: F401,F403
from questionbridge.ilias.matching import *  # noqa: F401,F403
from questionbridge.ilias.cloze import *  # noqa: F401,F403
from questionbridge.ilias.essay import *  # noqa: F401,F403
from questionbridge.ilias.keyword import *  # noqa: F401,F403
from questionbridge.ilias.kprim import *  # noqa: F401,F403
from questionbridge.ilias.longmenu import *  # noqa: F401,F403
from questionbridge.ilias.ordering import *  # noqa: F401,F403
from questionbridge.ilias.upload import *  # noqa: F401,F403
from questionbridge.ilias.subset import *  # noqa: F401,F403
from questionbridge.ilias.errortext import *  # noqa: F401,F403
from questionbridge.ilias.questions import *  # noqa: F401,F403
from questionbridge.moodle.render import *  # noqa: F401,F403
from questionbridge.moodle.writer import *  # noqa: F401,F403
from questionbridge.cli import *  # noqa: F401,F403


if __name__ == "__main__":
    sys.exit(main())
