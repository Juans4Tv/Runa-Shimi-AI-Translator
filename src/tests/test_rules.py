"""Pruebas de las reglas gramaticales deterministas Caquiona (números, ordinales, plural).

Ejecutar: python -m pytest src/tests/test_rules.py -q
"""
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent


@pytest.fixture(scope="module")
def t():
    for p in ("src/translate", "src/rag", "src/analyzer", "src/caquiona"):
        sys.path.insert(0, str(ROOT / p))
    from contextual import ContextualTranslator
    return ContextualTranslator()


# ---- números cardinales kch -> es -------------------------------------------
@pytest.mark.parametrize("kch,es", [
    ("kimsa chunka shuk", "31"),
    ("patsak pichka chunka chusku", "154"),
    ("ishkay waranka ishkay chunka sukta", "2,026"),
    ("chunka shuk", "11"),  # literal (frase) gana
    ("ishkay chunka", "20"),
])
def test_cardinal_kch_es(t, kch, es):
    r = t.translate_traced(kch, "kch_es")
    assert r["provenance"] == "caquiona"
    assert r["tgt"].replace(" ", "") == es.replace(" ", "")


# ---- ordinales kch -> es ----------------------------------------------------
@pytest.mark.parametrize("kch,es", [
    ("kimsa chunka shukniki", "trigésimo primero"),
    ("chunkaniki", "décimo"),
    ("patsakniki", "centésimo"),
])
def test_ordinal_kch_es(t, kch, es):
    r = t.translate_traced(kch, "kch_es")
    assert r["provenance"] == "caquiona"
    assert r["tgt"].strip().lower() == es


# ---- números es -> kch ------------------------------------------------------
@pytest.mark.parametrize("es,kch", [
    ("31", "kimsa chunka shuk"),
    ("154", "patsak pichka chunka chusku"),
    ("2026", "ishkay waranka ishkay chunka sukta"),
    ("treinta y uno", "kimsa chunka shuk"),
])
def test_cardinal_es_kch(t, es, kch):
    r = t.translate_traced(es, "es_kch")
    assert r["provenance"] == "caquiona"
    assert r["tgt"].strip().lower() == kch


@pytest.mark.parametrize("es,kch", [
    ("décimo", "chunkaniki"),
    ("trigésimo primero", "kimsa chunka shukniki"),
    ("centésimo", "patsakniki"),
])
def test_ordinal_es_kch(t, es, kch):
    r = t.translate_traced(es, "es_kch")
    assert r["provenance"] == "caquiona"
    assert r["tgt"].strip().lower() == kch


# ---- plural -kuna -----------------------------------------------------------
def test_plural_kuna(t):
    r = t.translate_traced("wasikuna", "kch_es")
    assert r["provenance"] == "caquiona"
    assert r["tgt"].strip().lower() == "casas"
    r2 = t.translate_traced("allkukuna", "kch_es")
    assert r2["tgt"].strip().lower() == "perros"


def test_literal_wins_over_rule(t):
    # "chunka shuk" (11) existe literal; "shukniki" (primero) existe literal
    r = t.translate_traced("chunka shuk", "kch_es")
    assert r["method"] == "caquiona_frase"
    r2 = t.translate_traced("primero", "es_kch")
    assert r2["method"] == "caquiona"


def test_rule_traceability(t):
    r = t.translate_traced("kimsa chunka shuk", "kch_es")
    caq = r["analysis"].get("caquiona")
    assert caq and caq.get("regla") == "cardinal"
    assert caq.get("n") == 31
    assert caq.get("entradas") and caq["entradas"][0].get("evidence")


def test_no_invention(t):
    # palabra sin evidencia ni patrón -> no se presenta como Caquiona validada
    r = t.translate_traced("zzzqw", "kch_es")
    assert r["provenance"] != "caquiona" or r["inferred"] is True


# =============================================================================
# CASOS Y POSPOSICIONES (kch -> es)
# =============================================================================
@pytest.mark.parametrize("kch,es,regla", [
    ("wasipi", "en casa", "caso_pi"),
    ("wasimanta", "desde casa", "caso_manta"),
    ("wasiman", "hacia casa", "caso_man"),
    ("wasipak", "para casa", "caso_pak"),
    ("wasiwan", "con casa", "caso_wan"),
    ("wasipa", "de casa", "caso_pa"),
    ("wasikaman", "hasta casa", "caso_kaman"),
    ("mayupi", "en río", "caso_pi"),
    ("ñanpi", "en camino", "caso_pi"),
])
def test_casos_kch_es(t, kch, es, regla):
    r = t.translate_traced(kch, "kch_es")
    assert r["provenance"] == "caquiona"
    assert r["tgt"].strip().lower() == es
    assert r["analysis"]["caquiona"]["regla"] == regla


def test_caso_acusativo_od(t):
    # kamu-ta = libro (OD): sin preposición, tallo atestiguado
    r = t.translate_traced("kamuta", "kch_es")
    assert r["provenance"] == "caquiona"
    assert "libro" in r["tgt"].lower()


@pytest.mark.parametrize("es,kch", [
    ("en la casa", "wasipi"),
    ("hacia la casa", "wasiman"),
    ("de quiénes", "pikunapak"),
])
def test_casos_es_kch(t, es, kch):
    r = t.translate_traced(es, "es_kch")
    assert r["provenance"] == "caquiona"
    assert r["tgt"].strip().lower() == kch


# =============================================================================
# INTERROGATIVAS Y NEGACIÓN
# =============================================================================
@pytest.mark.parametrize("kch,es", [
    ("pitak", "¿quién?"),
    ("imatak", "¿qué?"),
    ("maytatak", "¿por dónde?"),
    ("maypitak", "¿dónde?"),
    ("pikunamanta", "¿por quiénes?"),
])
def test_interrogativos_kch_es(t, kch, es):
    r = t.translate_traced(kch, "kch_es")
    assert r["provenance"] == "caquiona"
    assert r["tgt"].strip().lower() == es


def test_pregunta_sino_chu(t):
    # wasi + -chu -> pregunta sí/no
    r = t.translate_traced("wasichu", "kch_es")
    assert r["provenance"] == "caquiona"
    assert r["tgt"] == "¿casa?"


def test_negacion_mana_chu(t):
    r = t.translate_traced("mana shamunchu", "kch_es")
    assert r["provenance"] == "caquiona"
    assert r["tgt"].startswith("no ")
    assert r["analysis"]["caquiona"]["regla"] == "negacion"


def test_prohibitivo_ama_chu(t):
    r = t.translate_traced("ama tushuychu", "kch_es")
    assert r["provenance"] == "caquiona"
    assert "no bail" in r["tgt"]


@pytest.mark.parametrize("es,kch", [
    ("dónde", "maypitak"),
    ("cuánto", "mashnatak"),
    ("de dónde", "maymanta"),
    ("qué", "imatak"),
])
def test_interrogativos_es_kch(t, es, kch):
    r = t.translate_traced(es, "es_kch")
    assert r["provenance"] == "caquiona"
    assert r["tgt"].strip().lower() == kch


# =============================================================================
# ENCLÍTICOS DE ENFOQUE / VALIDACIÓN
# =============================================================================
def test_enclitico_constatativo_mi(t):
    r = t.translate_traced("paymi", "kch_es")
    assert r["provenance"] == "caquiona"
    assert r["analysis"]["caquiona"]["regla"] == "enclitico_mi"


def test_enclitico_citativo_shi(t):
    r = t.translate_traced("wawashi", "kch_es")
    assert r["provenance"] == "caquiona"
    assert r["tgt"].startswith("dicen que")


def test_enclitico_conjetural_cha(t):
    r = t.translate_traced("paycha", "kch_es")
    assert r["tgt"].startswith("quizás")


def test_enclitico_aditivo_pash(t):
    r = t.translate_traced("paypash", "kch_es")
    assert "también" in r["tgt"]


# =============================================================================
# MORFOLOGÍA VERBAL (kch -> es, análisis)
# =============================================================================
@pytest.mark.parametrize("kch,es", [
    ("killkanki", "escribes"),
    ("kallpan", "corre"),
    ("munani", "quiero"),
    ("kani", "soy"),
    ("kanki", "eres"),
    ("kanchik", "somos"),
    ("purinki", "caminas"),
    ("kallpankuna", "corren"),
])
def test_conjugacion_presente(t, kch, es):
    r = t.translate_traced(kch, "kch_es")
    assert r["provenance"] == "caquiona"
    assert r["analysis"]["caquiona"]["regla"] == "conjugacion"
    assert r["tgt"].strip().lower() == es


def test_conjugacion_gerundio(t):
    r = t.translate_traced("mikushpa", "kch_es")
    assert r["tgt"].strip().lower() == "comiendo"


def test_conjugacion_subjuntivo(t):
    r = t.translate_traced("mikuchun", "kch_es")
    assert r["tgt"] == "que coma"
    r2 = t.translate_traced("mikuchunkuna", "kch_es")
    assert r2["tgt"] == "que coman"


def test_conjugacion_imperativo(t):
    r = t.translate_traced("mikuy", "kch_es")
    assert r["tgt"].strip().lower() == "come"
    r2 = t.translate_traced("tushuychik", "kch_es")
    assert r2["tgt"].strip().lower() == "bailen"


def test_conjugacion_inclusivo(t):
    r = t.translate_traced("pukllashun", "kch_es")
    assert r["tgt"].strip().lower() == "vamos a jugar"


def test_provenance_referencia_para_tiempo_no_atestiguado(t):
    # morfemas de pasado/futuro (shka/rka) NO atestiguados en Caquiona ->
    # compatible='referencia' (no se afirma validación Caquiona)
    r = t.translate_traced("armashkani", "kch_es")
    assert r["provenance"] == "caquiona"
    assert r["analysis"]["caquiona"]["compatible"] == "referencia"


def test_stem_no_caquiona_no_se_presenta_como_caquiona(t):
    # "llamka" no está atestiguado en Caquiona -> NO se etiqueta como Caquiona
    r = t.translate_traced("llamkarkani", "kch_es")
    assert r["provenance"] != "caquiona"
