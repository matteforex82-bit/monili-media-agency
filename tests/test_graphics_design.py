"""Il regista grafico: catalogo chiuso, rotazione e storico (senza AI, senza rete)."""
import json
import random

import graphics_design as gd


def test_validate_keeps_only_catalog_values_and_clamps_time():
    design = gd.validate({"hook": "fumetto", "plate": "linea", "closing": "neon", "palette": "oro", "motion": "sale", "hookSeconds": 99})
    assert design["hook"] == "striscia" and design["closing"] == "crema"  # fuori catalogo: resta il classico
    assert design["plate"] == "linea" and design["palette"] == "oro" and design["motion"] == "sale"
    assert design["hookSeconds"] == 3.4
    assert gd.validate({"hookSeconds": "boh"})["hookSeconds"] == gd.PRESETS["classico"]["hookSeconds"]


def test_long_hook_cannot_use_the_label_pill():
    assert gd.validate({"hook": "etichetta"}, "Un blu che non passa inosservato quando lo indossi")["hook"] == "sottolineato"
    assert gd.validate({"hook": "etichetta"}, "Un blu intenso")["hook"] == "etichetta"


def test_every_preset_is_valid_as_it_is():
    for name, preset in gd.PRESETS.items():
        assert gd.validate(preset, "Frase breve") == {**preset}, name


def test_rotation_does_not_repeat_until_all_styles_were_used(tmp_path):
    path = tmp_path / "storico.json"
    seen = []
    for _ in range(len(gd.PRESETS)):
        name, design = gd.pick("auto", "Frase", gd.load_history(path))
        gd.remember(path, design, name)
        seen.append(name)
    assert sorted(seen) == sorted(gd.PRESETS)
    assert len(gd.load_history(path)) <= gd.HISTORY_SIZE


def test_chosen_style_is_used_as_requested(tmp_path):
    name, design = gd.pick("mosaico", "Frase", [])
    assert name == "mosaico" and design["scheme"] == "mosaico"


def test_scheme_comes_only_from_the_catalog():
    assert gd.validate({"scheme": "vetrina"})["scheme"] == "vetrina"
    assert gd.validate({"scheme": "fumetto"})["scheme"] == "classico"


def test_long_hook_moves_from_cornice_to_copertina():
    short = "Un blu che non passa inosservato."
    long = "Un blu che non passa inosservato, nemmeno sotto le luci della sera"
    assert gd.validate({"scheme": "cornice"}, short)["scheme"] == "cornice"
    assert gd.validate({"scheme": "cornice"}, long)["scheme"] == "copertina"


def test_signature_of_a_scheme_ignores_the_unused_blocks():
    a = {**gd.PRESETS["vetrina"], "hook": "etichetta"}
    assert gd.signature(a) == gd.signature(gd.PRESETS["vetrina"])
    assert gd.signature(gd.PRESETS["editoriale"]) != gd.signature(gd.PRESETS["classico"])


def test_every_scheme_has_at_least_one_preset():
    assert {preset["scheme"] for preset in gd.PRESETS.values()} == set(gd.SCHEMES)


def test_ai_choice_is_used_but_a_recent_repeat_falls_back_to_rotation(tmp_path):
    spec = {"hook": "editoriale", "plate": "linea", "closing": "sobria", "palette": "oro", "motion": "dissolve", "hookSeconds": 3}
    frames = [tmp_path / "f.jpg"]
    name, design = gd.pick("auto", "Frase", [], {}, frames, lambda prompt, images: json.dumps(spec))
    assert name == "ai" and design["plate"] == "linea"
    recent = [{"style": "ai", "design": design}]
    name, _ = gd.pick("auto", "Frase", recent, {}, frames, lambda prompt, images: json.dumps(spec))
    assert name in gd.PRESETS  # la stessa combinazione appena uscita: si ruota


def test_broken_or_missing_ai_falls_back_to_rotation(tmp_path):
    frames = [tmp_path / "f.jpg"]

    def broken(prompt, images):
        raise RuntimeError("Codex non risponde")

    assert gd.pick("auto", "Frase", [], {}, frames, broken)[0] in gd.PRESETS
    assert gd.pick("auto", "Frase", [], {}, frames, lambda p, i: "non è json")[0] in gd.PRESETS
    assert gd.pick("auto", "Frase", [], {}, [], lambda p, i: "{}")[0] in gd.PRESETS


def test_corrupt_history_file_is_ignored(tmp_path):
    path = tmp_path / "storico.json"
    path.write_text("{non json", encoding="utf-8")
    assert gd.load_history(path) == []
