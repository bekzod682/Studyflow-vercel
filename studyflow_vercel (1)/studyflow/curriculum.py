"""CURRICULUM: китайский 2.0 (HSK 1–6), английский, испанский, итальянский, французский и химия 7–11 классов.
Языковые курсы строятся из файлов со словами: число уроков зависит от числа слов (по ~5 слов на урок),
каждый 5-й урок — повторение, в конце уровня — итоговый экзамен."""
import random
from urllib.parse import quote_plus

import hsk1, hsk2, hsk3, hsk4, hsk5, hsk6, hsk_extra
import lang_en, lang_es, lang_it, lang_fr
from chem_data import CHEM_GRADES

WORDS_PER_LESSON = 5

TIPS_CN = [
    "Произносите каждое слово вслух 3 раза, следя за тонами.",
    "Записывайте иероглифы, соблюдая порядок черт: сверху вниз, слева направо.",
    "Составьте с каждым новым словом свою короткую фразу.",
    "Закройте перевод и вспомните значение каждого слова.",
    "Ошибка в тоне меняет смысл слова — проговаривайте тоны чётко.",
]
TIPS_OTHER = [
    "Произносите каждое слово вслух 3 раза.",
    "Составьте с каждым новым словом своё короткое предложение.",
    "Закройте перевод и вспомните значение каждого слова.",
    "Повторите слова завтра: так они лучше запомнятся.",
    "Выпишите слова в тетрадь и подпишите перевод.",
]
LANG_CFG = {
    "cn": {"writing": True, "intro_prefix": "Пиньинь: ", "intro_label": "Пиньинь", "tips": TIPS_CN},
    "en": {"writing": False, "intro_prefix": "Произношение: ", "intro_label": "Произношение", "tips": TIPS_OTHER},
    "es": {"writing": False, "intro_prefix": "Чтение: ", "intro_label": "Чтение", "tips": TIPS_OTHER},
    "it": {"writing": False, "intro_prefix": "Чтение: ", "intro_label": "Чтение", "tips": TIPS_OTHER},
    "fr": {"writing": False, "intro_prefix": "Чтение: ", "intro_label": "Чтение", "tips": TIPS_OTHER},
}


def _parse_vocab(text):
    words, topic = [], ""
    for line in text.strip().splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith("#"):
            topic = line[1:].strip()
            continue
        h, p, r = [x.strip() for x in line.split("|")]
        words.append({"h": h, "p": p, "r": r, "t": topic, "k": "w"})
    return words


def _parse_grammar(text):
    blocks, cur = [], None
    for line in text.strip().splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith("@@"):
            body = line[2:]
            intro = body.startswith("!")
            cur = {"title": body.lstrip("! ").strip(), "intro": intro, "text": "", "words": []}
            blocks.append(cur)
        elif "|" in line:
            h, p, r = [x.strip() for x in line.split("|")]
            cur["words"].append({"h": h, "p": p, "r": r, "t": cur["title"], "k": "w" if cur["intro"] else "s"})
        else:
            cur["text"] = (cur["text"] + " " + line).strip()
    return blocks


def _split(items, n):
    q, r = divmod(len(items), n)
    out, i = [], 0
    for k in range(n):
        size = q + (1 if k < r else 0)
        out.append(items[i:i + size])
        i += size
    return out


def _unique(words):
    seen, out = set(), []
    for w in words:
        if w["h"] not in seen:
            seen.add(w["h"])
            out.append(w)
    return out


def _build_level(lang, code, name_lang, ru, vocab, grammar):
    cfg = LANG_CFG[lang]
    words = _unique(_parse_vocab(vocab))
    blocks = _parse_grammar(grammar)
    intro = [b for b in blocks if b["intro"]]
    gram = [b for b in blocks if not b["intro"]]
    n_word_lessons = max(1, round(len(words) / WORDS_PER_LESSON))
    chunks = _split(words, n_word_lessons)
    total_content = len(intro) + len(gram) + n_word_lessons

    slots = [None] * total_content
    for i, b in enumerate(intro):
        slots[i] = ("intro", b)
    free = list(range(len(intro), total_content))
    for j, b in enumerate(gram):
        slots[free[int((j + 1) * len(free) / (len(gram) + 1))]] = ("grammar", b)
    it = iter(chunks)
    for i, s in enumerate(slots):
        if s is None:
            slots[i] = ("words", next(it))

    labels = {"words": "Слова", "grammar": "Грамматика", "review": "Повторение", "final": "Экзамен",
              "intro": cfg["intro_label"]}
    lessons, since_review = [], []

    def add(num, title, text, kind, wl, quiz_len=5):
        lessons.append({"num": num, "title": title, "text": text, "kind": kind, "label": labels[kind], "words": wl,
                        "focus": wl[0]["h"][0] if (cfg["writing"] and wl) else "", "quiz_len": quiz_len})
        return lessons[-1]

    for c, (kind, payload) in enumerate(slots):
        num = len(lessons) + 1
        if kind == "words":
            topics = []
            for w in payload:
                if w["t"] not in topics:
                    topics.append(w["t"])
            text = f"Тема урока: {', '.join(topics).lower()}. Новых слов: {len(payload)}. {cfg['tips'][num % len(cfg['tips'])]}"
            les = add(num, " · ".join(topics[:2]), text, "words", payload)
        elif kind == "grammar":
            les = add(num, "Грамматика: " + payload["title"], payload["text"], "grammar", payload["words"])
        else:
            les = add(num, cfg["intro_prefix"] + payload["title"], payload["text"], "intro", payload["words"])
        since_review.append(les)
        last = c == len(slots) - 1
        if last:
            num = len(lessons) + 1
            sample = random.Random(num * 7919).sample(words, min(15, len(words)))
            add(num, f"Итоговый экзамен {code}",
                f"Проверьте всё, что вы выучили на уровне {code}. Повторите слова и пройдите большой тест.",
                "final", sample, quiz_len=10)
        elif c % 4 == 3:
            num = len(lessons) + 1
            pool = _unique([w for l in since_review for w in l["words"]])
            sample = random.Random(num * 7919).sample(pool, min(10, len(pool)))
            add(num, f"Повторение: уроки {since_review[0]['num']}–{since_review[-1]['num']}",
                "Повторите слова последних четырёх уроков и пройдите тест.", "review", sample, quiz_len=8)
            since_review = []

    # «часть N» для повторяющихся названий
    counts = {}
    for l in lessons:
        counts[l["title"]] = counts.get(l["title"], 0) + 1
    seen = {}
    for l in lessons:
        if counts[l["title"]] > 1:
            seen[l["title"]] = seen.get(l["title"], 0) + 1
            l["title"] += f" — часть {seen[l['title']]}"

    pool_w = _unique(words + [w for b in blocks for w in b["words"] if w["k"] == "w"])
    pool_s = _unique([w for b in gram for w in b["words"]])
    return {"name": f"{code} {name_lang} ({ru} • {len(words)} слов)" if lang != "cn" else f"{code} ({ru} • {len(words)} слов)",
            "lessons": lessons, "pool_w": pool_w, "pool_s": pool_s, "lang": lang}


def _lang_course(title, desc, lang, levels):
    return {"title": title, "desc": desc,
            "levels": {key: _build_level(lang, code, name, ru, vocab, grammar) for key, code, name, ru, vocab, grammar in levels}}


CN_LEVELS = [
    ("hsk1", "HSK 1", "", "Начальный", hsk1.VOCAB + hsk_extra.HSK1, hsk1.GRAMMAR),
    ("hsk2", "HSK 2", "", "Базовый", hsk2.VOCAB + hsk_extra.HSK2, hsk2.GRAMMAR),
    ("hsk3", "HSK 3", "", "Средний", hsk3.VOCAB + hsk_extra.HSK3, hsk3.GRAMMAR),
    ("hsk4", "HSK 4", "", "Выше среднего", hsk4.VOCAB + hsk_extra.HSK4, hsk4.GRAMMAR),
    ("hsk5", "HSK 5", "", "Продвинутый", hsk5.VOCAB + hsk_extra.HSK5, hsk5.GRAMMAR),
    ("hsk6", "HSK 6", "", "Владение в совершенстве", hsk6.VOCAB + hsk_extra.HSK6, hsk6.GRAMMAR),
]

CURRICULUM = {
    "chinese": _lang_course("Китайский язык 2.0 🇨🇳", "HSK 1–6: от 300 слов на каждый уровень, пиньинь, грамматика, письмо и мини-тесты", "cn", CN_LEVELS),
    "english": _lang_course("Английский язык 🇬🇧", "A1–C2: слова с транскрипцией, грамматика и мини-тесты", "en", lang_en.LEVELS),
    "spanish": _lang_course("Испанский язык 🇪🇸", "A1–C2: слова, грамматика и мини-тесты", "es", lang_es.LEVELS),
    "italian": _lang_course("Итальянский язык 🇮🇹", "A1–C2: слова, грамматика и мини-тесты", "it", lang_it.LEVELS),
    "french": _lang_course("Французский язык 🇫🇷", "A1–C2: слова, грамматика и мини-тесты", "fr", lang_fr.LEVELS),
}


def _chem_levels():
    levels = {}
    for key, name, lessons in CHEM_GRADES:
        levels[key] = {"name": name, "lang": None, "lessons": [
            {"num": i, "title": t, "text": text, "kind": "lesson", "label": "Урок",
             "quiz": [{"q": q, "a": a, "w": list(w)} for q, a, *w in quiz]}
            for i, (t, text, quiz) in enumerate(lessons, 1)]}
    return levels


CURRICULUM["chemistry"] = {"title": "Химия 🧪", "desc": "Школьная химия с 7 по 11 класс: теория и мини-тесты по каждой теме",
                           "levels": _chem_levels()}

# Ссылка на видеоуроки уровня (поиск YouTube). Свою можно задать: "video": "https://www.youtube.com/embed/ID"
for _s in CURRICULUM.values():
    for _lv in _s["levels"].values():
        _q = quote_plus(f"{_s['title'].split(' ')[0]} {_lv['name'].split(' (')[0]} урок")
        _lv.setdefault("video", f"https://www.youtube.com/results?search_query={_q}")
