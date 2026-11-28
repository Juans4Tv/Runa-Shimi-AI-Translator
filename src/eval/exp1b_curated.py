"""Ampliación Parte B (Exp1): pares bilingües VERIFICADOS manualmente.

Cada par fue verificado contra el texto fuente (página + línea) del OCR ya
procesado (RK intro/anexos y Gramática Yunga). Se excluyen: glosas de diccionario,
pares ambiguos por entrelazado de columnas y material no verificable.

Reglas: solo kichwa_ecuador; sin inventar traducciones; sin Caquiona/Yanakona.

Formato: (kichwa, español, fuente, página)
"""
from __future__ import annotations

import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
OUT = ROOT / "data" / "eval" / "exp1"

# ---- RK (intro morfología + anexos) -----------------------------------------
RK_PAIRS = [
    ("Shamu-pa-y", "ven, por favor", "RK p30"),
    ("Tiyari-pa-y", "por favor, siéntate", "RK p30"),
    ("Micui alli", "comer es bueno", "RK p226 (Santo Tomás 1560)"),
    ("Yachayca allim", "saber es bueno", "RK p226 (Torres Rubio 1603)"),
    ("Rurrai tucuni", "puedo hacerlo", "RK p227 (París)"),
    ("Purinata tucushcani", "he tenido que andar", "RK p227 (París)"),
    ("Miku-sha nini", "quiero comer", "RK p231"),
    ("Rima-sha ninkichik", "(ustedes) quieren hablar", "RK p231"),
    ("Puñu-sha ninmi", "(él, ella) quiere dormir", "RK p231"),
    ("Puri-y kallarinchik", "comencemos a caminar", "RK p230"),
    ("Rima-y tukuni", "puedo hablar", "RK p230"),
    ("Rima-y-ta ushanki", "eres capaz de hablar", "RK p230"),
]

# ---- Gramática Yunga (páginas verificadas) ----------------------------------
GRAM_PAIRS = [
    # p31
    ("mikunchik", "nosotros comemos", "Yunga p31"),
    ("tushunkichik", "ustedes bailan", "Yunga p31"),
    ("mikuy", "come", "Yunga p31"),
    ("tushuy", "baila", "Yunga p31"),
    ("ama tushuychu", "no bailes", "Yunga p31"),
    ("mikuychik", "coman", "Yunga p31"),
    ("tushuychik", "bailen", "Yunga p31"),
    ("pukllashun", "juguemos (a una sola persona)", "Yunga p31"),
    ("pukllashunchik", "juguemos (a varias personas)", "Yunga p31"),
    ("yachashunchik", "aprendamos o estudiemos", "Yunga p31"),
    ("mikuchun", "que coma", "Yunga p31"),
    ("asichun", "que se ría", "Yunga p31"),
    # p32
    ("asichunkuna", "que se rían", "Yunga p32"),
    ("shamukpika rishun", "iremos cuando venga", "Yunga p32"),
    ("yanukpika shamusha", "vendré si cocinas", "Yunga p32"),
    ("yanushpa", "cocinando", "Yunga p32"),
    ("armashpa", "bañando", "Yunga p32"),
    ("mikushkani", "he comido", "Yunga p32"),
    ("urmashka", "ha caído", "Yunga p32"),
    ("llamkachini", "hago trabajar", "Yunga p32"),
    ("llamkachirkani", "hice trabajar", "Yunga p32"),
    ("llamkachisha", "haré trabajar", "Yunga p32"),
    # p33
    ("puñukuni", "estoy durmiendo", "Yunga p33"),
    ("killkakurkani", "estuve escribiendo", "Yunga p33"),
    ("mikukusha", "estaré comiendo", "Yunga p33"),
    ("rikurini", "me veo", "Yunga p33"),
    ("puñurin", "se duerme", "Yunga p33"),
    ("tiyaripay", "siéntese por favor", "Yunga p33"),
    # p36
    ("puñurikun", "está durmiéndose", "Yunga p36"),
    ("tukurikun", "está terminándose", "Yunga p36"),
    ("puñuchikuni", "estoy haciendo dormir", "Yunga p36"),
    ("tushuchikunki", "estás haciendo bailar", "Yunga p36"),
    ("killuyakun", "está amarillándose", "Yunga p36"),
    # p37
    ("rukuyakun", "está envejeciéndose", "Yunga p37"),
    ("tulluyakun", "está flaqueándose", "Yunga p37"),
    ("Chumpillina", "ceñirse con la faja", "Yunga p37"),
    ("yanapawanki", "ayúdame por favor", "Yunga p37"),
    ("armachiwanki", "báñame por favor", "Yunga p37"),
    # p44
    ("Mashna watatatak charinki", "¿cuántos años tienes?", "Yunga p44"),
    ("Mashna mashikunatak shamun", "¿cuántos amigos vienen?", "Yunga p44"),
    ("mamachu shamun", "¿viene mamá?", "Yunga p44"),
    ("mama shamunchu", "¿viene mamá?", "Yunga p44"),
    ("sumaklla", "qué bonita", "Yunga p44"),
    ("kuyaylla", "qué triste", "Yunga p44"),
    # p64 (interjecciones)
    ("nananmari", "¡Qué dolor!", "Yunga p64"),
    ("ananay", "¡Qué bonita!", "Yunga p64"),
    ("araray", "¡Qué ardor!, ¡qué calor!", "Yunga p64"),
    ("achachay", "¡Qué frío!", "Yunga p64"),
    ("pakta", "¡Todo!, ¡completo!", "Yunga p64"),
    ("añañaw", "¡Qué lindo!, ¡qué hermoso!, ¡qué sabroso!", "Yunga p64"),
    ("atatay", "¡Qué asco!", "Yunga p64"),
    ("ñatak", "¡Cuidado!", "Yunga p64"),
    ("anchuriy", "¡Quítate!, ¡retírate!", "Yunga p64"),
    ("haku", "¡Vamos!", "Yunga p64"),
    ("huyayay", "¡Viva!", "Yunga p64"),
    ("apuchika", "¡Caramba!", "Yunga p64"),
    ("ninanta", "¡Qué horror!", "Yunga p64"),
    ("kunan rikunki", "¡Ahora verás!", "Yunga p64"),
    ("kayka", "¡Toma!", "Yunga p64"),
    ("shay", "¡Mira!, ¡vea!", "Yunga p64"),
    ("riki", "¡Mira!", "Yunga p64"),
    ("hala hala", "¡Mira!, ¡vea!", "Yunga p64"),
    ("shuyay", "¡Espera!", "Yunga p64"),
    # p75
    ("Payka shuk celular karurimaytami rantishka", "Él ha adquirido un celular", "Yunga p75"),
    ("Ñukaka correo electrónico hillaypimi imatapash willani", "Yo comunico a través del correo electrónico", "Yunga p75"),
    ("Taxi antawapimi rirkani", "Me fui en taxi", "Yunga p75"),
    ("yurata pitiy", "corte el árbol", "Yunga p75"),
    ("aswata rakiy", "reparta esta chicha", "Yunga p75"),
    # p76
    ("Inti yachachikka Tungurahua markapimi llamkan", "El profesor Inti trabaja en la provincia de Tungurahua", "Yunga p76"),
    ("Kuri Sisa mashika paypa kuyashkata llamkakun", "Kuri Sisa acaricia a su amado", "Yunga p76"),
    ("Wasikunami urmashka", "Se han caído las casas", "Yunga p76"),
    ("Wiwakunami wañushka", "Se han muerto los animales", "Yunga p76"),
    ("Runakunami shamurka", "Vinieron los hombres", "Yunga p76"),
    ("ishkay warmimi chayarka", "Llegaron dos mujeres", "Yunga p76"),
    ("sukta watatami kaypi kawsani", "Aquí vivo seis años", "Yunga p76"),
    ("waranka llamata michini", "Pasto mil borregos", "Yunga p76"),
    ("Yachakuk wawakunaka sumaktami tushun", "Los estudiantes bailan hermoso", "Yunga p76"),
    ("Tukuy mashikuna tantanakushun", "Reunámonos todos los compañeros", "Yunga p76"),
    ("Tukuy mashikuna sumakta yachan", "Todos los compañeros aprenden lindo", "Yunga p76"),
    ("Pimantak kunki", "¿a quién das?", "Yunga p76"),
    ("Pimantatak shamunki", "¿por quién vienes?", "Yunga p76"),
    ("Piraykutak ruranki", "¿por quién haces?", "Yunga p76"),
    ("Pishi shamunka", "quién vendrá", "Yunga p76"),
    ("Piwantak kawsanki", "¿con quién vives?", "Yunga p76"),
    ("Pitatak kuyanki", "¿a quién amas?", "Yunga p76"),
    # p79
    ("wasiman riy", "vete a la casa", "Yunga p79"),
    ("wasiman riychik", "váyanse a la casa", "Yunga p79"),
    ("papata mikunki", "comerás papas", "Yunga p79"),
    ("papata mikunkichik", "comerán papas", "Yunga p79"),
    ("kichwata yachashunchik", "estudiemos kichwa", "Yunga p79"),
    ("papata mikushunchik", "comeremos papas", "Yunga p79"),
    ("mikupay", "coma por favor", "Yunga p79"),
    ("uyapay", "escuche por favor", "Yunga p79"),
    ("rikupay", "observe por favor", "Yunga p79"),
    # p80
    ("shamunkacha", "vendrá tal vez", "Yunga p80"),
    ("shamunkachari", "Él tal vez venga", "Yunga p80"),
    ("Kanshi mikunki", "Dicen que tú comerás", "Yunga p80"),
    ("Payshi shamunka", "Se comenta que él vendrá", "Yunga p80"),
    ("Ñukaka chuchita mikusha nirkani", "Yo quise comer pollo", "Yunga p80"),
    ("Ñukaka chuchita mikusha nini", "Yo quiero comer pollo", "Yunga p80"),
    ("Ñukaka chuchita mikusha nisha", "Yo querré comer pollo", "Yunga p80"),
    ("Ñukaka pay killkachun munarkani", "Yo deseé que él escriba", "Yunga p80"),
    ("Ñukaka pay killkachun munani", "Yo deseo que él escriba", "Yunga p80"),
    ("Ñukaka pay killkachun munasha", "Yo desearé que él escriba", "Yunga p80"),
    ("Payka Kan killkachun munarka", "Él deseó que tú escribas", "Yunga p80"),
    ("Payka Kan killkachun munan", "Él desea que tú escribas", "Yunga p80"),
    ("Kan killkachun munanka", "Él deseará que tú escribas", "Yunga p80"),
    # p81
    ("ñami rinayan", "ya me da ganas de irme", "Yunga p81"),
    ("ñami rinayachini", "ya quiero irme", "Yunga p81"),
]

CURATED = RK_PAIRS + GRAM_PAIRS


def write_ampliada() -> pathlib.Path:
    """Escribe parteB_oraciones.jsonl = fraseario original (47) + curados."""
    # fraseario original (ANEXO 4, págs 243-244)
    import sys
    sys.path.insert(0, str(ROOT / "src" / "eval"))
    from exp1_eval import extract_sentences  # noqa: E402

    base = extract_sentences()
    records = []
    seen = set()
    for s in base:
        key = (s["kch"].lower(), s["es"].lower())
        if key in seen:
            continue
        seen.add(key)
        records.append({"kch": s["kch"], "es": s["es"], "source": "RK ANEXO 4", "origin": "fraseario"})
    for kch, es, src in CURATED:
        key = (kch.lower(), es.lower())
        if key in seen:
            continue
        seen.add(key)
        records.append({"kch": kch, "es": es, "source": src, "origin": "curado_verificado"})

    out = OUT / "parteB_oraciones.jsonl"
    out.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in records), encoding="utf-8")
    return out


if __name__ == "__main__":
    p = write_ampliada()
    data = [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines()]
    n_cur = sum(1 for r in data if r["origin"] == "curado_verificado")
    print(f"total parte B: {len(data)} (fraseario: {len(data)-n_cur}, curados verificados: {n_cur})")
