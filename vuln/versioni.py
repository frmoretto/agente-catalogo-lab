"""Versioni come tuple di interi, mai come testo (16.10 > 16.9)."""
from __future__ import annotations


def parse_versione(s) -> tuple[int, ...] | None:
    """'16.4' -> (16, 4). Vuoto, None o non numerico -> None (dato sconosciuto)."""
    if s is None:
        return None
    testo = str(s).strip()
    if not testo:
        return None
    parti = testo.split(".")
    if not all(p.isdigit() for p in parti):
        return None
    return tuple(int(p) for p in parti)


def _versione_obbligatoria(s, contesto: str) -> tuple[int, ...]:
    v = parse_versione(s)
    if v is None:
        raise ValueError(f"versione non leggibile {s!r} in {contesto!r}")
    return v


def in_intervallo(v, spec: str) -> bool:
    """True se la versione cade in uno degli intervalli dello spec.

    Spec come nel bollettino: termini separati da virgola, ciascuno `A-B`
    (estremi inclusi) oppure `<X`. Versione o spec non leggibili sollevano
    ValueError: chi chiama decide "da verificare", qui non si indovina.
    """
    versione = v if isinstance(v, tuple) else _versione_obbligatoria(v, "versione")
    if spec is None or not str(spec).strip():
        raise ValueError("spec delle versioni colpite vuoto")
    for termine in str(spec).split(","):
        termine = termine.strip()
        if not termine:
            continue
        if termine.startswith("<"):
            limite = _versione_obbligatoria(termine[1:], termine)
            if versione < limite:
                return True
        elif "-" in termine:
            a, b = termine.split("-", 1)
            if _versione_obbligatoria(a, termine) <= versione <= _versione_obbligatoria(b, termine):
                return True
        else:
            raise ValueError(f"termine di intervallo non riconosciuto: {termine!r}")
    return False


def _intervalli(spec: str) -> list[tuple[tuple[int, ...] | None, tuple[int, ...], bool]]:
    """Spec -> [(minimo o None, massimo, massimo_incluso)]. Solleva ValueError se illeggibile."""
    if spec is None or not str(spec).strip():
        raise ValueError("spec delle versioni vuoto")
    risultato = []
    for termine in str(spec).split(","):
        termine = termine.strip()
        if not termine:
            continue
        if termine.startswith("<"):
            risultato.append((None, _versione_obbligatoria(termine[1:], termine), False))
        elif "-" in termine:
            a, b = termine.split("-", 1)
            risultato.append((_versione_obbligatoria(a, termine), _versione_obbligatoria(b, termine), True))
        else:
            raise ValueError(f"termine di intervallo non riconosciuto: {termine!r}")
    if not risultato:
        raise ValueError("spec delle versioni vuoto")
    return risultato


def contenuto(base: str, aggiornamento: str) -> bool:
    """True se ogni intervallo di `base` sta dentro un intervallo di `aggiornamento`
    (l'aggiornamento allarga o conferma). Spec illeggibili: ValueError."""
    nuovi = _intervalli(aggiornamento)
    for b_min, b_max, b_incl in _intervalli(base):
        def dentro(n):
            n_min, n_max, n_incl = n
            if n_min is not None and (b_min is None or b_min < n_min):
                return False
            if b_incl and not n_incl:
                return b_max < n_max
            return b_max <= n_max
        if not any(dentro(n) for n in nuovi):
            return False
    return True
