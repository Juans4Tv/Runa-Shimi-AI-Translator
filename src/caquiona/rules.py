"""Reglas gramaticales deterministas del Runa Shimi de Caquiona.

Capa de reglas generativas basadas en EVIDENCIA del corpus:
- Cardinales: "formación 10+1" (chunka shuk = 11), "2*10" (ishkay chunka = 20),
  "2*100" (ishkay patsak = 200), "1000" (shuk waranka), "millón" (hunu).
- Ordinales: "número+niki" (shukniki = primero, ..., pichkaniki = quinto).
- Plural: "variante plural" (-kuna; armankuna, paykuna, kankuna).
- Casos: sufijación nominal (-pi locativo, -man alativo, -manta ablativo,
  -wan instrumental/comitativo, -pa/-pak genitivo/dativo, -ta acusativo,
  -kama/-kaman limitativo, -rayku causal, -shina comparativo, -pura recíproco).
- Interrogativas y negación: -tak con pronombres interrogativos (PITAK,
  MAYTATAK); -chu; estructura discontinua mana/ama ... -chu.
- Enclíticos de enfoque/validación: -mi, -shi/-si, -cha, -ka, -lla, -pash,
  -rak, -ña.
- Morfología verbal (kch -> análisis): presente (-ni -nki -n -nchik -nkichik
  -nkuna), pasado (-rka-, -shka-), futuro (-sha -nka -shun), imperativo
  (-y, -ychik, -pay cortesía, -shun inclusivo), subjuntivo (-chun), gerundio
  (-shpa), subordinador (-kpi), condicional (-man), causativo (-chi-).

Salida de números kch->es: dígitos con separador de miles (estilo del corpus).
Ordinales compuestos en español: forma expandida estándar ("trigésimo primero").

Morfemas verbales de pasado/futuro (rka, shka, sha, nka, shun) y algunos
enclíticos NO están atestiguados en el corpus Caquiona; provienen de la
referencia Yunga/RK (kichwa_ecuador) y la capa de traducción los marca con
compatible_caquiona='referencia' (no se afirma validación Caquiona).
"""
from __future__ import annotations

import re

# ---- dígitos cardinales atestiguados ----------------------------------------
KICHWA_DIGITS = {
    0: "illak", 1: "shuk", 2: "ishkay", 3: "kimsa", 4: "chusku",
    5: "pichka", 6: "sukta", 7: "kanchis", 8: "pusak", 9: "iskun",
}
KICHWA_TO_DIGIT = {v: k for k, v in KICHWA_DIGITS.items()}
KICHWA_WORDS = set(KICHWA_DIGITS.values()) | {"chunka", "patsak", "waranka", "hunu"}
KICHWA_ORDINAL_SUFFIX = "niki"

EVIDENCE = {
    "cardinal": "corpus Caquiona (formación 10+1, 2*10, 2*100, 1000, millón)",
    "ordinal": "corpus Caquiona (número+niki: shukniki..pichkaniki)",
    "plural": "corpus Caquiona (variante plural -kuna: armankuna, paykuna)",
    "caso": "sufijos de caso atestiguados (RK p.23 + corpus Caquiona: mayu-pi, ñan-pi, kamu-ta, kaya-kaman)",
    "interrogativo": "pronombres interrogativos + -tak (Caquiona PITAK=¿quién?, MAYTATAK=¿por dónde?)",
    "negacion": "estructura discontinua mana/ama ... -chu (RK p.34, Yunga p.31)",
    "conjugacion": "sufijos de persona/tiempo atestiguados (Caquiona killka-nki, kallpa-n, ka-nchik; Yunga p.54-56)",
    "enclitico": "enclíticos de modalidad/validación (RK p.30: -mi, -shi, -cha, -chu, -ka, -lla, -pash, -rak, -ña)",
}

# ---- español -----------------------------------------------------------------
SPANISH_UNITS = {1: "uno", 2: "dos", 3: "tres", 4: "cuatro", 5: "cinco", 6: "seis",
                 7: "siete", 8: "ocho", 9: "nueve"}
SPANISH_TEENS = {11: "once", 12: "doce", 13: "trece", 14: "catorce", 15: "quince",
                 16: "dieciséis", 17: "diecisiete", 18: "dieciocho", 19: "diecinueve"}
SPANISH_TENS = {10: "diez", 20: "veinte", 30: "treinta", 40: "cuarenta", 50: "cincuenta",
                60: "sesenta", 70: "setenta", 80: "ochenta", 90: "noventa"}
SPANISH_ORDINAL_BASE = {1: "primero", 2: "segundo", 3: "tercero", 4: "cuarto", 5: "quinto",
                        6: "sexto", 7: "séptimo", 8: "octavo", 9: "noveno"}
SPANISH_ORDINAL_ROUND = {10: "décimo", 20: "vigésimo", 30: "trigésimo", 40: "cuadragésimo",
                         50: "quincuagésimo", 60: "sexagésimo", 70: "septuagésimo",
                         80: "octogésimo", 90: "nonagésimo", 100: "centésimo",
                         1000: "milésimo", 1000000: "millonésimo"}


def number_to_kichwa(n: int) -> str:
    """Número entero -> frase cardinal Runa Shimi (formas atestiguadas)."""
    if not isinstance(n, int) or n < 0:
        raise ValueError(f"número inválido: {n}")
    if n == 0:
        return "illak"
    if n < 10:
        return KICHWA_DIGITS[n]
    if n < 20:
        return "chunka" + (" " + KICHWA_DIGITS[n - 10] if n > 10 else "")
    out = []
    rest = n
    # millones
    if rest >= 1000000:
        m, rest = divmod(rest, 1000000)
        out.append("shuk hunu" if m == 1 else f"{KICHWA_DIGITS[m]} hunu")
    # miles
    if rest >= 1000:
        k, rest = divmod(rest, 1000)
        out.append("shuk waranka" if k == 1 else f"{KICHWA_DIGITS[k]} waranka")
    # centenas
    if rest >= 100:
        c, rest = divmod(rest, 100)
        out.append("patsak" if c == 1 else f"{KICHWA_DIGITS[c]} patsak")
    # decenas
    if rest >= 10:
        t, u = divmod(rest, 10)
        out.append("chunka" if t == 1 and u == 0 else
                   ("chunka" if t == 1 else f"{KICHWA_DIGITS[t]} chunka"))
        if t == 1 and u:
            out.append(KICHWA_DIGITS[u])
        elif u:
            out.append(KICHWA_DIGITS[u])
    elif rest:
        out.append(KICHWA_DIGITS[rest])
    return " ".join(out)


def number_to_spanish(n: int) -> str:
    """Número entero -> dígitos con separador de miles (estilo corpus)."""
    return f"{n:,}".replace(",", ",") if n >= 1000000 else f"{n:,}"


def ordinal_to_kichwa(n: int) -> str:
    """Número -> ordinal Runa Shimi (número + niki)."""
    return number_to_kichwa(n) + KICHWA_ORDINAL_SUFFIX


def number_to_spanish_ordinal(n: int) -> str:
    """Número -> ordinal español expandido (estándar)."""
    if n <= 0:
        raise ValueError(f"ordinal inválido: {n}")
    if n < 10:
        return SPANISH_ORDINAL_BASE[n]
    if n in SPANISH_ORDINAL_ROUND:
        return SPANISH_ORDINAL_ROUND[n]
    if n < 100:
        tens = (n // 10) * 10
        unit = n % 10
        return f"{SPANISH_ORDINAL_ROUND[tens]} {SPANISH_ORDINAL_BASE[unit]}"
    if n < 1000:
        hundreds = (n // 100) * 100
        rest = n % 100
        if hundreds == 100:
            head = "centésimo"
        else:
            head = f"{SPANISH_ORDINAL_BASE[n // 100]} centésimo"
        if rest == 0:
            return head
        return f"{head} {number_to_spanish_ordinal(rest)}"
    if n < 1000000:
        thousand = n // 1000
        rest = n % 1000
        head = "milésimo" if thousand == 1 else f"{number_to_spanish_ordinal(thousand)} milésimo"
        if rest == 0:
            return head
        return f"{head} {number_to_spanish_ordinal(rest)}"
    return "millonésimo"


# ---- parsing kichwa -> entero ------------------------------------------------
def kichwa_to_number(tokens: list[str]) -> int | None:
    """Reconoce una frase numérica Runa Shimi -> entero (o None si no es número).

    Estructura: [X hunu] [X waranka] [X patsak] [X chunka [unidad]] [unidad]
    (X = dígito que multiplica la base; chunka = 10 o 10+unidad).
    """
    tokens = [t.strip().lower() for t in tokens if t.strip()]
    if not tokens or not all(t in KICHWA_WORDS for t in tokens):
        return None
    bases = {"hunu": 1_000_000, "waranka": 1_000, "patsak": 100, "chunka": 10}
    acc = 0
    i = 0
    n = len(tokens)
    while i < n:
        t = tokens[i]
        if t in KICHWA_TO_DIGIT:
            d = KICHWA_TO_DIGIT[t]
            if i + 1 < n and tokens[i + 1] in bases:
                base = bases[tokens[i + 1]]
                acc += d * base
                i += 2
                # decena con unidad: chunka X (11..19) o X chunka Y
                if base == 10 and i < n and tokens[i] in KICHWA_TO_DIGIT:
                    acc += KICHWA_TO_DIGIT[tokens[i]]
                    i += 1
            else:
                acc += d
                i += 1
        elif t == "chunka":
            acc += 10
            i += 1
            if i < n and tokens[i] in KICHWA_TO_DIGIT:
                acc += KICHWA_TO_DIGIT[tokens[i]]
                i += 1
        elif t == "patsak":
            acc += 100
            i += 1
        elif t == "waranka":
            acc += 1000
            i += 1
        elif t == "hunu":
            acc += 1_000_000
            i += 1
        else:
            return None
    return acc


# ---- parsing español -> entero ----------------------------------------------
_SPANISH_CARDINAL_TO_INT = {**{v: k for k, v in SPANISH_UNITS.items()},
                            **{v: k for k, v in SPANISH_TEENS.items()},
                            **{v: k for k, v in SPANISH_TENS.items()},
                            "cien": 100, "ciento": 100, "mil": 1000, "millón": 1000000,
                            "millones": 1000000}
_SPANISH_ORDINAL_TO_INT = {**{v: k for k, v in SPANISH_ORDINAL_BASE.items()},
                           **{v: k for k, v in SPANISH_ORDINAL_ROUND.items()},
                           "undécimo": 11, "duodécimo": 12}


def spanish_cardinal_to_int(s: str) -> int | None:
    s = s.strip().lower().replace("-", " ")
    if re.fullmatch(r"\d{1,9}", s):
        return int(s)
    words = [w for w in s.split() if w]
    total = 0
    current = 0
    for w in words:
        if w == "y":
            continue
        if w not in _SPANISH_CARDINAL_TO_INT:
            return None
        v = _SPANISH_CARDINAL_TO_INT[w]
        if v >= 1000:
            current = (current if current else 1) * v
            total += current
            current = 0
        elif v == 100:
            current = (current if current else 1) * 100
        else:
            current += v
    return total + current


def spanish_ordinal_to_int(s: str) -> int | None:
    s = s.strip().lower()
    if s in _SPANISH_ORDINAL_TO_INT:
        return _SPANISH_ORDINAL_TO_INT[s]
    # compuestos "trigésimo primero" / "centésimo quinto"
    words = [w for w in s.split() if w]
    if len(words) == 2:
        a, b = words
        if a in _SPANISH_ORDINAL_TO_INT and b in _SPANISH_ORDINAL_TO_INT:
            base = _SPANISH_ORDINAL_TO_INT[a]
            unit = _SPANISH_ORDINAL_TO_INT[b]
            if base >= 10 and unit < 10:
                return base + unit
    return None


def is_spanish_number(s: str) -> bool:
    return spanish_cardinal_to_int(s) is not None


def is_spanish_ordinal(s: str) -> bool:
    return spanish_ordinal_to_int(s) is not None


def spanish_plural(word: str) -> str:
    """Plural español estándar: vocal->+s, consonante->+es, z->ces, -ión->iones."""
    w = word.strip()
    low = w.lower()
    if low.endswith("z"):
        return w[:-1] + "ces"
    if low.endswith(("s", "x")) and len(w) > 1 and low[-2] in "aeiou":
        return w
    if low.endswith("ión"):
        return w[:-3] + "iones"
    if low.endswith("a") or low.endswith("e") or low.endswith("i") or low.endswith("o") or low.endswith("u"):
        return w + "s"
    return w + "es"


# =============================================================================
# SINTÁXIS DE CASOS Y POSPOSICIONES (sufijación nominal)
# =============================================================================
# (sufijo, función, preposición_es, evidencia, atestado_en_Caquiona)
CASO_SUFIJOS = [
    ("kaman", "limitativo", "hasta", "Caquiona KAYA-KAMAN, CHISHI-KAMAN", True),
    ("manta", "ablativo", "desde", "RK 23 (Mayu-manta shamuni) + Caquiona PIKUNA-MANTA", True),
    ("rayku", "causal", "por", "RK 23 (Unkuy-rayku wañurka)", False),
    ("kama", "limitativo", "hasta", "RK 23 (Quito-kama paktamurkakuna)", True),
    ("shina", "comparativo", "como", "RK 23 (Amawta-shina kawsan)", False),
    ("pura", "recíproco", "entre", "RK 23 (Wawa-pura pukllan)", False),
    ("pak", "dativo/benefactivo", "para", "RK 23 (Yaya-pak-mi) + Caquiona ñuka-pak, PIKUNA-PAK", True),
    ("man", "alativo", "hacia", "RK 23 (Pakcha-man chayamunki)", False),
    ("wan", "instrumental/comitativo", "con", "RK 23 (Apu-wan rimanchik)", False),
    ("pi", "locativo", "en", "RK 23 (Raymi Pampa-pi) + Caquiona mayu-pi, ñan-pi", True),
    ("pa", "genitivo/posesivo", "de", "RK 23 (Runa-pa yuyaykuna)", False),
    ("ta", "acusativo/OD", "", "RK 23 (Wawa-ta kuyani) + Caquiona kamu-ta", True),
]
CASO_SUFIJOS_SORTED = sorted(CASO_SUFIJOS, key=lambda x: len(x[0]), reverse=True)
CASO_PREP_ES = {s: p for s, _f, p, _e, _a in CASO_SUFIJOS}
CASO_ATESTADO = {s: a for s, _f, _p, _e, a in CASO_SUFIJOS}
# preposición española -> sufijo de caso (para generar es->kch)
ES_PREP_TO_CASO = {
    "en": "pi", "hacia": "man", "hasta": "kama", "desde": "manta",
    "con": "wan", "para": "pak", "entre": "pura", "como": "shina",
    "por": "rayku", "de": "pa",
}
ES_DETS = {"el", "la", "los", "las", "un", "una", "unos", "unas"}


def detectar_caso(tok: str) -> tuple[str, str] | None:
    """Si el token termina en sufijo de caso, devuelve (sufijo, tallo)."""
    t = tok.strip().lower()
    for suf, *_ in CASO_SUFIJOS_SORTED:
        if t.endswith(suf) and len(t) - len(suf) >= 2:
            return suf, t[: len(t) - len(suf)]
    return None


def parsear_caso_es(q: str) -> tuple[str, str] | None:
    """Reconoce 'prep (+art) + sustantivo' en español -> (prep, sustantivo)."""
    words = [w for w in q.strip().lower().split() if w]
    if len(words) < 2 or words[0] not in ES_PREP_TO_CASO:
        return None
    noun = [w for w in words[1:] if w not in ES_DETS]
    if not noun:
        return None
    return words[0], " ".join(noun)


# =============================================================================
# INTERROGATIVAS Y NEGACIÓN
# =============================================================================
# Pronombres interrogativos base -> español (forma ¿...?)
KICHWA_PREGUNTA = {
    "pi": "quién", "ima": "qué", "imata": "qué", "may": "dónde",
    "maypi": "dónde", "mayta": "por dónde", "maymanta": "de dónde",
    "maykan": "cuál", "mashna": "cuánto", "imashina": "cómo",
    "ima pacha": "cuándo", "pikuna": "quiénes",
}
# Formas interrogativas atestiguadas palabra completa
PREGUNTA_EXACTA = {
    "pitak": "¿quién?", "maytatak": "¿por dónde?", "imatak": "¿qué?",
    "maypitak": "¿dónde?", "mashnatak": "¿cuánto?", "pikunapak": "¿de quiénes?",
    "pikunamanta": "¿por quiénes?", "pikunaman": "¿hacia quiénes?",
}
# español interrogativo -> kichwa (generación es->kch)
ES_PREGUNTA_TO_KCH = {
    "quién": "pitak", "quien": "pitak", "quiénes": "pikuna",
    "de quiénes": "pikunapak", "por quiénes": "pikunamanta",
    "dónde": "maypitak", "donde": "maypitak", "por dónde": "maytatak",
    "qué": "imatak", "cuál": "maykan", "cuánto": "mashnatak",
    "cómo": "imashina", "de dónde": "maymanta",
}


def detectar_interrogativo(q: str) -> str | None:
    """Reconoce un interrogativo kch -> forma española '¿...?' (o None)."""
    t = q.strip().lower()
    if t in PREGUNTA_EXACTA:
        return PREGUNTA_EXACTA[t]
    if t in KICHWA_PREGUNTA:
        return f"¿{KICHWA_PREGUNTA[t]}?"
    for base, gl in KICHWA_PREGUNTA.items():
        if t == base + "tak":
            return f"¿{gl}?"
    return None


# =============================================================================
# ENCLÍTICOS DE ENFOQUE Y VALIDACIÓN
# =============================================================================
# (sufijo, función, prefijo/posfijo_es, evidencia, atestado_en_Caquiona)
ENCLITICOS = [
    ("pash", "aditivo", "también", "RK 30 (Wawa-pash kanchapimi pukllan)", False),
    ("rak", "continuativo", "todavía", "RK 30 (Wawa-rak ... pukllanrakmi)", False),
    ("ña", "discontinuativo", "ya", "RK 30 (Wawa-ña kanchapimi)", False),
    ("mi", "constatativo", "", "RK 30 (Wawa-mi) + Caquiona Allin-mi kanchik", True),
    ("shi", "citativo", "dicen que", "RK 30 (Wawa-shi)", False),
    ("si", "citativo", "dicen que", "variante ortográfica Caquiona/Inga (sh->s)", True),
    ("cha", "conjetural", "quizás", "RK 30 (Wawa-cha) / RK 34 (shamunka-cha)", False),
    ("lla", "limitativo", "solamente", "RK/RK 30 (llakilla)", False),
    ("ka", "tópico", "", "RK 34 (Chay muyu-ka)", False),
]
ENCLITICOS_SORTED = sorted(ENCLITICOS, key=lambda x: len(x[0]), reverse=True)
ENCLI_ES = {s: p for s, _f, p, _e, _a in ENCLITICOS}
ENCLI_ATESTADO = {s: a for s, _f, _p, _e, a in ENCLITICOS}


def detectar_enclitico(tok: str) -> tuple[str, str] | None:
    """Si el token termina en enclítico -> (sufijo, tallo)."""
    t = tok.strip().lower()
    for suf, *_ in ENCLITICOS_SORTED:
        if t.endswith(suf) and len(t) - len(suf) >= 2:
            return suf, t[: len(t) - len(suf)]
    return None


# =============================================================================
# MORFOLOGÍA VERBAL (conjugación por tiempo y persona; kch -> análisis)
# =============================================================================
# (sufijo_persona, índice_español, etiqueta)
VERBO_PERSONA = [
    ("nkichik", 4, "ustedes"),
    ("nkuna", 5, "ellos"),
    ("nchik", 3, "nosotros"),
    ("nki", 1, "tú"),
    ("ni", 0, "yo"),
    ("n", 2, "él"),
]
# (sufijo_tiempo, tiempo, etiqueta) — más largos primero
TIEMPO_MARCA = [
    ("shka", "pasado", "imperfecto/perfecto"),
    ("shun", "futuro", "futuro"),
    ("nka", "futuro", "futuro"),
    ("rka", "pasado", "pretérito"),
    ("sha", "futuro", "futuro"),
]
PRONOMBRE_ES = ["yo", "tú", "él", "nosotros", "ustedes", "ellos"]


def _persona_sufijo(rest: str) -> tuple[int, str] | None:
    for psuf, idx, _lbl in VERBO_PERSONA:
        if rest.endswith(psuf) and len(rest) - len(psuf) >= 2:
            return idx, psuf
    return None


def _analizar_verbo(tok: str) -> dict | None:
    """Segmenta una forma verbal kch en raíz y morfemas.

    Devuelve None si no encaja en ningún patrón. Los morfemas que NO están
    atestiguados en el corpus Caquiona (rka, shka, sha, nka, shun, man, chun,
    kpi, shpa, etc.) provienen de la referencia Yunga/RK (kichwa_ecuador);
    la capa de traducción lo marca con compatible_caquiona='referencia'.
    """
    t = tok.strip().lower()
    if len(t) < 3:
        return None

    def make(raiz, persona, psuf, tiempo, tsuf, modo, morfemas, cortesia=False):
        return {"raiz": raiz, "persona": persona, "persona_suf": psuf,
                "tiempo": tiempo, "tiempo_suf": tsuf, "modo": modo,
                "cortesia": cortesia, "causativo": False, "morfemas": morfemas}

    # condicional: raíz + persona + -man
    if t.endswith("man") and len(t) - 3 >= 4:
        core = t[:-3]
        p = _persona_sufijo(core)
        if p:
            idx, psuf = p
            return make(core[: -len(psuf)], idx, psuf, "condicional", "man",
                        "condicional", [psuf, "man"])
    # gerundio -shpa
    if t.endswith("shpa") and len(t) - 4 >= 3:
        return make(t[:-4], None, None, None, None, "gerundio", ["shpa"])
    # subordinador -kpi (+ -ka)
    if t.endswith("ka") and len(t) - 2 >= 6 and t[:-2].endswith("kpi"):
        return make(t[:-5], None, None, None, None, "subordinador", ["kpi", "ka"])
    if t.endswith("kpi") and len(t) - 3 >= 3:
        return make(t[:-3], None, None, None, None, "subordinador", ["kpi"])
    # subjuntivo/imperativo 3ª -chun (+ -kuna)
    if t.endswith("kuna") and len(t) - 4 >= 7 and t[:-4].endswith("chun"):
        return make(t[:-8], 5, None, None, None, "subjuntivo", ["chun", "kuna"])
    if t.endswith("chun") and len(t) - 4 >= 3:
        return make(t[:-4], 2, None, None, None, "subjuntivo", ["chun"])
    # imperativo inclusivo -shun / -shunchik
    if t.endswith("shunchik") and len(t) - 8 >= 3:
        return make(t[:-8], 3, None, "imperativo", "shun", "imperativo_inclusivo",
                    ["shun", "chik"])
    if t.endswith("shun") and len(t) - 4 >= 3:
        return make(t[:-4], 3, None, "imperativo", "shun", "imperativo_inclusivo",
                    ["shun"])
    # imperativo cortés -pay
    if t.endswith("pay") and len(t) - 3 >= 3:
        return make(t[:-3], 1, None, None, None, "imperativo", ["pay"], cortesia=True)
    # imperativo plural -ychik
    if t.endswith("ychik") and len(t) - 5 >= 3:
        return make(t[:-5], 4, None, None, None, "imperativo", ["ychik"])
    # imperativo singular -y
    if t.endswith("y") and len(t) - 1 >= 3:
        return make(t[:-1], 1, None, None, None, "imperativo", ["y"])
    # indicativo: persona al final (con o sin marca de tiempo antes)
    p = _persona_sufijo(t)
    if p:
        idx, psuf = p
        core = t[: -len(psuf)]
        for tsuf, tiempo, _lbl in TIEMPO_MARCA:
            if core.endswith(tsuf) and len(core) - len(tsuf) >= 3:
                raiz = core[: -len(tsuf)]
                return make(raiz, idx, psuf, tiempo, tsuf, "indicativo", [tsuf, psuf])
        raiz = core
        if len(raiz) >= 2:
            return make(raiz, idx, psuf, "presente", None, "indicativo", [psuf])
        return None
    # sin persona al final: tiempo solo (-shka participio, o -rka/-nka/-sha 3ª)
    for tsuf, tiempo, _lbl in TIEMPO_MARCA:
        if t.endswith(tsuf) and len(t) - len(tsuf) >= 3:
            raiz = t[: -len(tsuf)]
            if tsuf == "shka":
                return make(raiz, None, None, "perfecto", tsuf, "participio", [tsuf])
            return make(raiz, 2, None, tiempo, tsuf, "indicativo", [tsuf])
    return None


def marcar_causativo(info: dict) -> dict:
    """Post-proceso: raíz + -chi- (causativo) antes de tiempo/persona."""
    raiz = info.get("raiz", "")
    if raiz.endswith("chi") and len(raiz) - 3 >= 3:
        info["raiz"] = raiz[:-3]
        info["causativo"] = True
        info["morfemas"] = ["chi"] + list(info["morfemas"])
    return info


def analizar_verbo(tok: str) -> dict | None:
    """Analiza y devuelve el segmento con causativo aplicado (público)."""
    res = _analizar_verbo(tok)
    return marcar_causativo(res) if res else None


# ---- conjugación española (para naturalizar kch->es) -------------------------
SPANISH_PRESENTE_IRREG = {
    "querer": ["quiero", "quieres", "quiere", "queremos", "queréis", "quieren"],
    "poder": ["puedo", "puedes", "puede", "podemos", "podéis", "pueden"],
    "venir": ["vengo", "vienes", "viene", "venimos", "venís", "vienen"],
    "ir": ["voy", "vas", "va", "vamos", "vais", "van"],
    "ser": ["soy", "eres", "es", "somos", "sois", "son"],
    "estar": ["estoy", "estás", "está", "estamos", "estáis", "están"],
    "decir": ["digo", "dices", "dice", "decimos", "decís", "dicen"],
    "tener": ["tengo", "tienes", "tiene", "tenemos", "tenéis", "tienen"],
    "hacer": ["hago", "haces", "hace", "hacemos", "hacéis", "hacen"],
    "ver": ["veo", "ves", "ve", "vemos", "veis", "ven"],
    "dar": ["doy", "das", "da", "damos", "dais", "dan"],
    "dormir": ["duermo", "duermes", "duerme", "dormimos", "dormís", "duermen"],
    "jugar": ["juego", "juegas", "juega", "jugamos", "jugáis", "juegan"],
    "reír": ["río", "ríes", "ríe", "reímos", "reís", "ríen"],
}
IRREG_TIEMPOS = {
    "ser": {"pasado": ["fui", "fuiste", "fue", "fuimos", "fuisteis", "fueron"],
            "imperfecto": ["era", "eras", "era", "éramos", "erais", "eran"],
            "futuro": ["seré", "serás", "será", "seremos", "seréis", "serán"],
            "condicional": ["sería", "serías", "sería", "seríamos", "seríais", "serían"],
            "gerundio": "siendo"},
    "estar": {"pasado": ["estuve", "estuviste", "estuvo", "estuvimos", "estuvisteis", "estuvieron"],
              "imperfecto": ["estaba", "estabas", "estaba", "estábamos", "estabais", "estaban"],
              "futuro": ["estaré", "estarás", "estará", "estaremos", "estaréis", "estarán"],
              "condicional": ["estaría", "estarías", "estaría", "estaríamos", "estaríais", "estarían"],
              "gerundio": "estando"},
    "ir": {"pasado": ["fui", "fuiste", "fue", "fuimos", "fuisteis", "fueron"],
           "imperfecto": ["iba", "ibas", "iba", "íbamos", "ibais", "iban"],
           "futuro": ["iré", "irás", "irá", "iremos", "iréis", "irán"],
           "condicional": ["iría", "irías", "iría", "iríamos", "iríais", "irían"],
           "gerundio": "yendo"},
    "hacer": {"pasado": ["hice", "hiciste", "hizo", "hicimos", "hicisteis", "hicieron"],
              "futuro": ["haré", "harás", "hará", "haremos", "haréis", "harán"],
              "gerundio": "haciendo"},
    "poder": {"pasado": ["pude", "pudiste", "pudo", "pudimos", "pudisteis", "pudieron"],
              "futuro": ["podré", "podrás", "podrá", "podremos", "podréis", "podrán"],
              "gerundio": "pudiendo"},
    "querer": {"pasado": ["quise", "quisiste", "quiso", "quisimos", "quisisteis", "quisieron"],
               "futuro": ["querré", "querrás", "querrá", "querremos", "querréis", "querrán"],
               "gerundio": "queriendo"},
    "venir": {"pasado": ["vine", "viniste", "vino", "vinimos", "vinisteis", "vinieron"],
              "futuro": ["vendré", "vendrás", "vendrá", "vendremos", "vendréis", "vendrán"],
              "gerundio": "viniendo"},
    "tener": {"pasado": ["tuve", "tuviste", "tuvo", "tuvimos", "tuvisteis", "tuvieron"],
              "futuro": ["tendré", "tendrás", "tendrá", "tendremos", "tendréis", "tendrán"],
              "gerundio": "teniendo"},
    "decir": {"pasado": ["dije", "dijiste", "dijo", "dijimos", "dijisteis", "dijeron"],
              "futuro": ["diré", "dirás", "dirá", "diremos", "diréis", "dirán"],
              "gerundio": "diciendo"},
    "ver": {"pasado": ["vi", "viste", "vio", "vimos", "visteis", "vieron"],
            "futuro": ["veré", "verás", "verá", "veremos", "veréis", "verán"],
            "gerundio": "viendo"},
    "dar": {"pasado": ["di", "diste", "dio", "dimos", "disteis", "dieron"],
            "futuro": ["daré", "darás", "dará", "daremos", "daréis", "darán"],
            "gerundio": "dando"},
}


def _stem_ending(inf: str) -> tuple[str, str | None]:
    v = inf.strip().lower().rstrip(".")
    if v.endswith("ar"):
        return v[:-2], "ar"
    if v.endswith("er"):
        return v[:-2], "er"
    if v.endswith("ir"):
        return v[:-2], "ir"
    return v, None


def conjuga_es(inf: str, idx: int | None, tiempo: str = "presente",
               modo: str = "indicativo") -> str | None:
    """Conjuga un infinitivo español al índice de persona/tiempo pedido.

    tiempo: presente, pasado, imperfecto, futuro, condicional, perfecto, gerundio.
    modo: indicativo, imperativo, subjuntivo, participio.
    """
    if not inf:
        return None
    v = inf.strip().lower().rstrip(".").split("/")[0].strip()
    stem, ending = _stem_ending(v)
    if modo == "gerundio" or tiempo == "gerundio":
        if v in IRREG_TIEMPOS and IRREG_TIEMPOS[v].get("gerundio"):
            return IRREG_TIEMPOS[v]["gerundio"]
        if ending == "ar":
            return stem + "ando"
        if ending in ("er", "ir"):
            return stem + "iendo"
        return f"{v} -ando"
    if modo == "subjuntivo":
        if idx is None:
            idx = 2
        if ending == "ar":
            endings = ("e", "es", "e", "emos", "éis", "en")
        elif ending in ("er", "ir"):
            endings = ("a", "as", "a", "amos", "áis", "an")
        else:
            return f"que {v}"
        return stem + endings[idx]
    if modo == "participio":
        return stem + ("ado" if ending == "ar" else "ido") if ending else f"{v} (participio)"
    if modo == "imperativo":
        if idx == 4:
            return stem + ("en" if ending == "ar" else "an") if ending else v
        return stem + ("a" if ending == "ar" else "e") if ending else v
    if idx is None:
        return v
    # indicativo
    if tiempo == "presente":
        if v in SPANISH_PRESENTE_IRREG:
            return SPANISH_PRESENTE_IRREG[v][idx]
        endings = {"ar": ("o", "as", "a", "amos", "áis", "an"),
                   "er": ("o", "es", "e", "emos", "éis", "en"),
                   "ir": ("o", "es", "e", "imos", "ís", "en")}
        return stem + endings[ending][idx] if ending else f"{PRONOMBRE_ES[idx]} {v}"
    if tiempo == "pasado":
        if v in IRREG_TIEMPOS:
            return IRREG_TIEMPOS[v]["pasado"][idx]
        endings = ("é", "aste", "ó", "amos", "asteis", "aron") if ending == "ar" \
            else ("í", "iste", "ió", "imos", "isteis", "ieron")
        return stem + endings[idx] if ending else f"{PRONOMBRE_ES[idx]} {v}"
    if tiempo == "imperfecto":
        if v in IRREG_TIEMPOS:
            return IRREG_TIEMPOS[v].get("imperfecto", IRREG_TIEMPOS[v]["pasado"])[idx]
        endings = ("aba", "abas", "aba", "ábamos", "abais", "aban") if ending == "ar" \
            else ("ía", "ías", "ía", "íamos", "íais", "ían")
        return stem + endings[idx] if ending else f"{PRONOMBRE_ES[idx]} {v}"
    if tiempo == "futuro":
        if v in IRREG_TIEMPOS:
            return IRREG_TIEMPOS[v]["futuro"][idx]
        endings = ("é", "ás", "á", "emos", "éis", "án")
        return v + endings[idx]
    if tiempo == "condicional":
        if v in IRREG_TIEMPOS and "condicional" in IRREG_TIEMPOS[v]:
            return IRREG_TIEMPOS[v]["condicional"][idx]
        endings = ("ía", "ías", "ía", "íamos", "íais", "ían")
        return v + endings[idx]
    if tiempo in ("perfecto",):
        if modo == "participio":
            return stem + ("ado" if ending == "ar" else "ido") if ending else v
        aux = conjuga_es("haber", idx, "presente") or ""
        return f"{aux} {stem + ('ado' if ending == 'ar' else 'ido')}"
    return f"{PRONOMBRE_ES[idx]} {v}"


def es_verbo_gloss(gloss: str) -> bool:
    """¿El gloss español parece infinitivo de verbo?"""
    g = gloss.strip().lower()
    for sep in ("/", ",", ";"):
        g = g.split(sep)[0].strip()
    g = g.rstrip(".")
    if g in ("ser", "ir", "ver", "dar", "oir", "oír"):
        return True
    return g.endswith(("ar", "er", "ir")) and len(g) >= 3
