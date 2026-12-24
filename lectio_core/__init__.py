"""Shared runtime services used by the Lectio application entry point."""


def _pictures_at_the_margin():
    """Every picture the app puts in a Word file stands at the text's own left edge: an inline picture without
    stated distances is drawn about 3 mm in from the margin by LibreOffice (the app's own view)."""
    try:
        from docx.oxml.shape import CT_Inline
    except Exception:
        return
    if getattr(CT_Inline, '_lectio_margins', False):
        return
    original = CT_Inline.new

    def new(cls, *args, **kwargs):
        inline = original(*args, **kwargs)
        for name in ('distT', 'distB', 'distL', 'distR'):
            if inline.get(name) is None:
                inline.set(name, '0')
        return inline
    CT_Inline.new = classmethod(new)
    CT_Inline._lectio_margins = True


_pictures_at_the_margin()
