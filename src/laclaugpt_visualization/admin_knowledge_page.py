"""Admin knowledge-base guide page (issue #330, acceptance item 1).

The researcher guide for the shared knowledge base lives in the private
repository as ``knowledge_base/README.md`` — what researchers may change, how a
change is reviewed, and how a revision is recovered. Issue #330 requires that
guide to be *in* the private dashboard, not only in Git.

This page renders that file read-only inside the private admin profile. It does
not copy or rewrite the guide: it reads the checkout named by
``LACLAUGPT_KB_ROOT``, so the dashboard cannot silently drift from the ledger it
documents, and a missing checkout degrades to an instruction rather than a
traceback.

Fail-closed: the gate is :func:`admin_wiki_page.require_admin`, the same one the
wiki, codebook, dataset and resolution pages use. Outside admin mode the tab is
never mounted by ``app.py``, and calling the renderer directly raises.

No network, no LLM, no secrets: one file read and one manifest count.
"""

from __future__ import annotations

import os
from pathlib import Path

from laclaugpt_visualization.admin_profile import AdminProfileError
from laclaugpt_visualization.admin_wiki_page import require_admin
from laclaugpt_visualization.config import Settings

#: Environment variable naming the LaclauGPT-Private checkout that holds the guide.
KB_ROOT_ENV = "LACLAUGPT_KB_ROOT"

GUIDE_RELATIVE = Path("knowledge_base") / "README.md"
MANIFEST_RELATIVE = Path("knowledge_base") / "files.sha256"

__all__ = [
    "KB_ROOT_ENV",
    "AdminProfileError",
    "guide_root",
    "guide_path",
    "manifest_path",
    "manifest_summary",
    "read_guide",
    "render_admin_knowledge",
    "require_admin",
]


def guide_root(environ: dict[str, str] | None = None) -> Path | None:
    """Return the configured LaclauGPT-Private checkout, or ``None`` if unset.

    ``None`` is a normal state, not an error: the dashboard may run on a host
    that has no private checkout. The page then explains how to configure it.
    """
    source = os.environ if environ is None else environ
    raw = str(source.get(KB_ROOT_ENV, "")).strip()
    return Path(raw).expanduser() if raw else None


def guide_path(root: Path) -> Path:
    return Path(root) / GUIDE_RELATIVE


def manifest_path(root: Path) -> Path:
    return Path(root) / MANIFEST_RELATIVE


def read_guide(path: Path) -> tuple[str | None, str]:
    """Read the guide.

    Returns ``(text, message)``. ``text`` is ``None`` when the guide cannot be
    read, and ``message`` then explains what to do; it never contains a path
    outside the configured root or any credential.
    """
    try:
        return Path(path).read_text(encoding="utf-8"), ""
    except FileNotFoundError:
        return None, (
            "Knowledge-base guide not found. Set "
            f"{KB_ROOT_ENV} to the LaclauGPT-Private checkout that contains "
            "knowledge_base/README.md."
        )
    except OSError as exc:  # permission, encoding, I/O
        return None, f"Knowledge-base guide unreadable ({type(exc).__name__})."
    except UnicodeDecodeError:
        return None, "Knowledge-base guide is not valid UTF-8; refusing to render it."


def manifest_summary(path: Path) -> dict[str, object]:
    """Summarize ``knowledge_base/files.sha256`` without verifying it.

    Verification belongs to ``knowledge_base/verify_restore.sh``; the dashboard
    only reports whether the manifest is present and how many entries it lists,
    so an operator can see the guide and its checksum set together.
    """
    try:
        lines = Path(path).read_text(encoding="utf-8").splitlines()
    except OSError:
        return {"present": False, "entries": 0}
    entries = [line for line in lines if line.strip() and not line.startswith("#")]
    return {"present": True, "entries": len(entries)}


def render_admin_knowledge(settings: Settings) -> None:
    """Streamlit page for the private admin dashboard (issue #330).

    Imported lazily so the module stays importable in headless tests.
    """
    import streamlit as st

    try:
        require_admin(settings)
    except AdminProfileError as exc:
        st.error(str(exc))
        return

    root = guide_root()
    if root is None:
        st.info(
            "The knowledge-base guide is not configured on this host. Set "
            f"`{KB_ROOT_ENV}` to the LaclauGPT-Private checkout; the page reads "
            "`knowledge_base/README.md` from it and stores no copy of its own."
        )
        return

    text, message = read_guide(guide_path(root))
    if text is None:
        st.warning(message)
        return

    summary = manifest_summary(manifest_path(root))
    st.caption(
        "Read-only. Source: knowledge_base/README.md in the private repository. "
        "Change control: issue #330."
    )
    if summary["present"]:
        st.caption(
            f"Checksum manifest present: {summary['entries']} entries. "
            "Verify a revision with knowledge_base/verify_restore.sh."
        )
    else:
        st.caption("Checksum manifest not found next to the guide.")
    st.markdown(text)
